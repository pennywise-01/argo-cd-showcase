pipeline {
  agent any

  environment {
    NEXUS_REGISTRY = '<NEXUS_REGISTRY_IP>:<NEXUS_DOCKER_PORT>'
    NEXUS_CREDS    = credentials('nexus-credentials')
    GITLAB_CREDS   = credentials('gitlab-api-token')
    APP_REPO_URL   = 'http://gitlab.local/devops/devops.git'
    IMAGE_TAG      = "${env.BUILD_NUMBER}"
  }

  stages {

    stage('Checkout App Repo') {
      steps {
        script {
          checkout([
            $class: 'GitSCM',
            branches: [[name: '*/master']],
            userRemoteConfigs: [[
              url: "${APP_REPO_URL}",
              credentialsId: 'gitlab-api-token'
            ]]
          ])
          env.APP_GIT_COMMIT = sh(script: 'git rev-parse HEAD', returnStdout: true).trim()
          echo "App repo commit: ${env.APP_GIT_COMMIT}"
        }
      }
    }

    stage('Detect Changed Services') {
      steps {
        script {
          def allServices = ['web', 'api', 'greeter', 'auth', 'billing', 'cart', 'catalog', 'notification', 'orders', 'payment', 'search', 'shipping', 'user']
          def changedServices = []
          def commitFile = '/var/jenkins_home/last_app_commit.txt'
          def prevCommit = sh(script: "cat ${commitFile} 2>/dev/null || echo ''", returnStdout: true).trim()

          if (prevCommit == '') {
            echo "No previous commit found — building all services"
            changedServices = allServices
          } else {
            echo "Comparing ${prevCommit}..${env.APP_GIT_COMMIT}"
            def changedFiles = sh(
              script: "git diff --name-only ${prevCommit}..${env.APP_GIT_COMMIT}",
              returnStdout: true
            ).trim().split('\n')

            def serviceSet = [] as Set
            for (f in changedFiles) {
              for (svc in allServices) {
                if (f.startsWith("src/${svc}/")) {
                  serviceSet.add(svc)
                }
              }
              if (f.startsWith('k8s/') || f.equals('Jenkinsfile') || f.equals('argocd-app.yaml')) {
                echo "Non-service file changed: ${f} — skipping build"
              }
            }
            changedServices = serviceSet as List
          }

          if (changedServices.size() == 0) {
            echo "No service code changes detected. Skipping build."
            env.SKIP_BUILD = 'true'
          } else {
            echo "Changed services: ${changedServices}"
            env.CHANGED_SERVICES = changedServices.join(',')
          }

          // Save current commit for next build
          sh "echo ${env.APP_GIT_COMMIT} > ${commitFile}"
        }
      }
    }

    stage('Build & Push Images') {
      when {
        expression { env.SKIP_BUILD != 'true' }
      }
      steps {
        script {
          def services = env.CHANGED_SERVICES.split(',')

          sh "docker login ${NEXUS_REGISTRY} -u ${NEXUS_CREDS_USR} -p ${NEXUS_CREDS_PSW}"

          for (svc in services) {
            echo "Building ${svc}..."
            sh "docker build -t ${NEXUS_REGISTRY}/${svc}:${IMAGE_TAG} src/${svc}/"
            sh "docker tag ${NEXUS_REGISTRY}/${svc}:${IMAGE_TAG} ${NEXUS_REGISTRY}/${svc}:latest"
            echo "Pushing ${svc}..."
            sh "docker push ${NEXUS_REGISTRY}/${svc}:${IMAGE_TAG}"
            sh "docker push ${NEXUS_REGISTRY}/${svc}:latest"
          }
        }
      }
    }

    stage('Update K8s Manifests') {
      when {
        expression { env.SKIP_BUILD != 'true' }
      }
      steps {
        script {
          def services = env.CHANGED_SERVICES.split(',')

          for (svc in services) {
            echo "Updating image tag for ${svc}..."
            sh "sed -i 's|image: ${NEXUS_REGISTRY}/${svc}:.*|image: ${NEXUS_REGISTRY}/${svc}:${IMAGE_TAG}|' k8s/${svc}.yaml"
          }

          sh """
            git config user.name 'Jenkins CI'
            git config user.email 'jenkins@local'
            git add k8s/
            git commit -m "Update image tags to build #${IMAGE_TAG} for: ${env.CHANGED_SERVICES}" || echo "No changes to commit"
            git push http://${GITLAB_CREDS_USR}:${GITLAB_CREDS_PSW}@gitlab.local/devops/devops.git HEAD:master
          """
        }
      }
    }

    stage('ArgoCD Sync Status') {
      when {
        expression { env.SKIP_BUILD != 'true' }
      }
      steps {
        script {
          def services = env.CHANGED_SERVICES.split(',')
          def runnerImage = "${NEXUS_REGISTRY}/argocd-runner:latest"

          // Pull the argocd-runner image (credentials already set from Build stage)
          sh "docker pull ${runnerImage} || true"

          for (svc in services) {
            echo ""
            echo "=== Syncing ${svc} via ArgoCD ==="

            // Sync only the changed resources (Deployment + Service) for this service
            sh """docker run --rm --network=host ${runnerImage} sh -c '
              argocd app get demo-app --server argocd.local --insecure --grpc-web --refresh 2>/dev/null
              argocd app sync demo-app --server argocd.local --insecure --grpc-web \
                --resource apps:Deployment:${svc} \
                --resource :Service:${svc} \
                --timeout 60 2>&1
            '"""

            echo "Waiting for ${svc} to finish syncing..."
            sh """docker run --rm --network=host ${runnerImage} sh -c '
              argocd app wait demo-app --server argocd.local --insecure --grpc-web \
                --resource apps:Deployment:${svc} \
                --sync --timeout 60 2>&1
            '"""

            // Report sync and health status for this service
            def syncStatus = sh(
              script: """docker run --rm --network=host -i ${runnerImage} sh -s ${svc} <<'ARGOSCRIPT'
argocd app get demo-app --server argocd.local --insecure --grpc-web --output json 2>/dev/null \\
  | jq -r --arg svc "\$1" '.status.resources[] | select(.name == \$svc) | "\\(.kind): Sync: \\(.status) | Health: \\(.health.status)"'
ARGOSCRIPT""",
              returnStdout: true
            ).trim()

            if (syncStatus == "null" || syncStatus == "") {
              echo "  Resource '${svc}' not found in ArgoCD status"
            } else {
              echo "  ${syncStatus}"
            }
          }

          echo ""
          echo "=== Full ArgoCD app status ==="
          sh "docker run --rm --network=host ${runnerImage} sh -c 'argocd app get demo-app --server argocd.local --insecure --grpc-web 2>/dev/null | grep -E \"Sync Status|Health Status|Target|Revision\"'"
        }
      }
    }

    stage('Deploy Notification') {
      steps {
        script {
          if (env.SKIP_BUILD == 'true') {
            echo "No changes detected — nothing to deploy."
          } else {
            echo "Images pushed to Nexus and manifests updated for: ${env.CHANGED_SERVICES}"
            echo "ArgoCD sync status checked above."
          }
        }
      }
    }
  }

  post {
    always {
      sh "docker logout ${NEXUS_REGISTRY} || true"
    }
    failure {
      echo "Pipeline failed!"
    }
    success {
      script {
        if (env.SKIP_BUILD == 'true') {
          echo "Pipeline succeeded — no changes to deploy."
        } else {
          echo "Pipeline succeeded! ArgoCD will pick up the changes for: ${env.CHANGED_SERVICES}"
        }
      }
    }
  }
}
