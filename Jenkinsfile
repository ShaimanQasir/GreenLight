pipeline {
  agent any

  environment {
    REGISTRY = "${env.DOCKER_REGISTRY ?: 'ghcr.io/greenlight'}"
    TAG      = "${env.GIT_COMMIT ? env.GIT_COMMIT.take(7) : 'dev'}"
    NS       = 'idea-validator'
  }

  options {
    disableConcurrentBuilds()
    timestamps()
  }

  triggers {
    cron('0 2 * * *')
  }

  stages {
    stage('Checkout') {
      steps {
        checkout scm
      }
    }

    stage('Backend Lint, Test & Retrieval Gate') {
      steps {
        sh '''
          python3 -m venv .venv-ci
          . .venv-ci/bin/activate
          pip install --no-cache-dir -r backend/requirements-dev.txt
          ruff check backend eval jobs
          mypy backend eval jobs
          pytest backend eval/retrieval jobs/finetune/tests -v --tb=short
        '''
      }
    }

    stage('Frontend Test & Build') {
      steps {
        dir('frontend') {
          sh '''
            npm ci
            npm run lint
            npm run test
            npm run build
          '''
        }
      }
    }

    stage('Build & Push 8 Distinct Images to GHCR') {
      steps {
        script {
          def imageTargets = [
            'm-gateway'     : 'backend/gateway/Dockerfile',
            'm-data'        : 'backend/profile/Dockerfile',
            'm-orchestrator': 'backend/orchestrator/Dockerfile',
            'm-scouts'      : 'backend/scouts/Dockerfile',
            'm-tools'       : 'backend/tools/Dockerfile',
            'm-agents'      : 'backend/scorer/Dockerfile',
            'm-verdict'     : 'backend/verdict/Dockerfile',
            'frontend'      : 'frontend/Dockerfile'
          ]
          imageTargets.each { imgName, df ->
            def img = "${REGISTRY}/${imgName}:${TAG}"
            sh """
              docker build -f ${df} -t ${img} .
              docker push ${img}
            """
          }
        }
      }
    }

    stage('Deploy to Kubernetes') {
      steps {
        sh '''
          if kubectl -n "$NS" get secret greenlight-secrets >/dev/null 2>&1; then
            echo "Preserving existing live Secret/greenlight-secrets during apply..."
            python3 - <<'PY' | kubectl apply -f -
import subprocess
rendered = subprocess.check_output(["kubectl", "kustomize", "k8s/base"], text=True)
docs, buf = [], []
for line in rendered.splitlines():
    if line.strip() == "---":
        if buf:
            docs.append(buf)
            buf = []
    else:
        buf.append(line)
if buf:
    docs.append(buf)
kept = [d for d in docs if not ("kind: Secret" in d and "  name: greenlight-secrets" in d)]
print((chr(10) + "---" + chr(10)).join(chr(10).join(d) for d in kept))
PY
          else
            kubectl apply -k k8s/base
          fi
        '''
        sh """
          kubectl -n ${NS} set image deployment/m1-gateway m1-gateway=${REGISTRY}/m-gateway:${TAG}
          kubectl -n ${NS} set image deployment/m2-profile alembic-migrate=${REGISTRY}/m-data:${TAG} m2-profile=${REGISTRY}/m-data:${TAG}
          kubectl -n ${NS} set image deployment/m6-rag m6-rag=${REGISTRY}/m-data:${TAG}
          kubectl -n ${NS} set image deployment/m7-analyst m7-analyst=${REGISTRY}/m-data:${TAG}
          kubectl -n ${NS} set image deployment/m13-agentops m13-agentops=${REGISTRY}/m-data:${TAG}
          kubectl -n ${NS} set image deployment/m3-orchestrator m3-orchestrator=${REGISTRY}/m-orchestrator:${TAG}
          kubectl -n ${NS} set image deployment/m4-scouts m4-scouts=${REGISTRY}/m-scouts:${TAG}
          kubectl -n ${NS} set image deployment/m5-tools m5-tools=${REGISTRY}/m-tools:${TAG}
          kubectl -n ${NS} set image deployment/m8-ideation m8-ideation=${REGISTRY}/m-agents:${TAG}
          kubectl -n ${NS} set image deployment/m9-validators m9-validators=${REGISTRY}/m-agents:${TAG}
          kubectl -n ${NS} set image deployment/m10-scorer m10-scorer=${REGISTRY}/m-agents:${TAG}
          kubectl -n ${NS} set image deployment/m12-critic m12-critic=${REGISTRY}/m-agents:${TAG}
          kubectl -n ${NS} set image deployment/m11-verdict m11-verdict=${REGISTRY}/m-verdict:${TAG}
          kubectl -n ${NS} set image deployment/frontend frontend=${REGISTRY}/frontend:${TAG}

          kubectl -n ${NS} rollout status deployment/m2-profile --timeout=180s
          kubectl -n ${NS} rollout status deployment/m6-rag --timeout=180s
          kubectl -n ${NS} rollout status deployment/m7-analyst --timeout=180s
          kubectl -n ${NS} rollout status deployment/m11-verdict --timeout=180s
          kubectl -n ${NS} rollout status deployment/m10-scorer --timeout=180s
          kubectl -n ${NS} rollout status deployment/m3-orchestrator --timeout=180s
          kubectl -n ${NS} rollout status deployment/m1-gateway --timeout=180s
          kubectl -n ${NS} rollout status deployment/frontend --timeout=180s
        """
      }
    }

    stage('Smoke Test & Eval Gate') {
      steps {
        sh """
          kubectl -n ${NS} wait --for=condition=ready pod -l app=m1-gateway --timeout=120s
          kubectl -n ${NS} exec deploy/m1-gateway -- python -c "import urllib.request; r=urllib.request.urlopen('http://127.0.0.1:8000/ready'); assert r.status==200"
          kubectl -n ${NS} delete job greenlight-eval-manual greenlight-ragops-manual --ignore-not-found
          kubectl -n ${NS} create job --from=cronjob/m13-eval-nightly greenlight-eval-manual
          kubectl -n ${NS} create job --from=cronjob/m6-ragops-eval-daily greenlight-ragops-manual
          kubectl -n ${NS} wait --for=condition=complete job/greenlight-eval-manual --timeout=240s || (kubectl -n ${NS} logs job/greenlight-eval-manual && exit 1)
          kubectl -n ${NS} wait --for=condition=complete job/greenlight-ragops-manual --timeout=240s || (kubectl -n ${NS} logs job/greenlight-ragops-manual && exit 1)
        """
      }
    }
  }

  post {
    failure {
      echo 'Pipeline failed — rolling back gateway and reporting diagnostics.'
      sh "kubectl -n ${NS} rollout undo deployment/m1-gateway || true"
    }
    always {
      sh 'rm -rf .venv-ci'
    }
  }
}
