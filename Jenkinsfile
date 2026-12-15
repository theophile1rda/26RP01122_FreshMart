pipeline {
    agent any

    options {
        timestamps()
        buildDiscarder(logRotator(numToKeepStr: '20'))
        disableConcurrentBuilds()
    }

    parameters {
        choice(
            name: 'DEPLOY_TARGET',
            choices: ['compose', 'kubernetes', 'helm'],
            description: 'Target environment for automated deployment'
        )
        booleanParam(
            name: 'SKIP_DEPLOY',
            defaultValue: false,
            description: 'Run build, test, and SAST only without deploying'
        )
    }

    environment {
        APP_VERSION = "1.1.${env.BUILD_NUMBER}"
        API_IMAGE   = "freshmart-api:${APP_VERSION}"
        WEB_IMAGE   = "freshmart-web:${APP_VERSION}"
        WEB_PORT    = "8088"
        PG_TEST_CON = "freshmart-pg-test-${env.BUILD_NUMBER}"
        TEST_DB_URL = "postgresql+psycopg://freshmart:freshmart@127.0.0.1:5433/freshmart_test"
    }

    stages {
        stage('Checkout') {
            steps {
                checkout scm
            }
        }

        stage('Build Application') {
            parallel {
                stage('Build Backend') {
                    steps {
                        dir('backend') {
                            script {
                                if (isUnix()) {
                                    sh '''
                                        python3 -m venv .venv
                                        . .venv/bin/activate
                                        pip install --upgrade pip
                                        pip install -r requirements.txt -r requirements-dev.txt
                                        python -m compileall -q app
                                    '''
                                } else {
                                    bat '''
                                        python -m venv .venv
                                        .venv\\Scripts\\python.exe -m pip install --upgrade pip
                                        .venv\\Scripts\\python.exe -m pip install -r requirements.txt -r requirements-dev.txt
                                        .venv\\Scripts\\python.exe -m compileall -q app
                                    '''
                                }
                            }
                        }
                    }
                }
                stage('Build Frontend') {
                    steps {
                        dir('frontend') {
                            script {
                                if (isUnix()) {
                                    sh '''
                                        npm ci --no-audit --no-fund
                                        npm run lint
                                        npm run build
                                    '''
                                } else {
                                    bat '''
                                        call npm.cmd ci --no-audit --no-fund
                                        call npm.cmd run lint
                                        call npm.cmd run build
                                    '''
                                }
                            }
                        }
                    }
                }
            }
        }

        stage('Unit Tests') {
            parallel {
                stage('Backend Unit Tests') {
                    steps {
                        dir('backend') {
                            script {
                                if (isUnix()) {
                                    sh '''
                                        . .venv/bin/activate
                                        mkdir -p test-results
                                        pytest -m unit -v --junitxml=test-results/unit-junit.xml
                                    '''
                                } else {
                                    bat '''
                                        if not exist test-results mkdir test-results
                                        .venv\\Scripts\\pytest.exe -m unit -v --junitxml=test-results\\unit-junit.xml
                                    '''
                                }
                            }
                        }
                    }
                }
                stage('Frontend Unit Tests') {
                    steps {
                        dir('frontend') {
                            script {
                                if (isUnix()) {
                                    sh 'npm test'
                                } else {
                                    bat 'call npm.cmd test'
                                }
                            }
                        }
                    }
                }
            }
            post {
                always {
                    junit allowEmptyResults: true, testResults: 'backend/test-results/unit-junit.xml'
                }
            }
        }

        stage('Integration Tests') {
            steps {
                script {
                    if (isUnix()) {
                        sh """
                            docker rm -f ${PG_TEST_CON} >/dev/null 2>&1 || true
                            docker run -d --name ${PG_TEST_CON} \
                                -e POSTGRES_DB=freshmart_test \
                                -e POSTGRES_USER=freshmart \
                                -e POSTGRES_PASSWORD=freshmart \
                                -p 5433:5432 postgres:16-alpine
                            for i in \$(seq 1 20); do
                                docker exec ${PG_TEST_CON} pg_isready -U freshmart -d freshmart_test && break
                                sleep 1
                            done
                        """
                        dir('backend') {
                            sh """
                                . .venv/bin/activate
                                mkdir -p test-results
                                TEST_DATABASE_URL=${TEST_DB_URL} pytest -m integration -v --junitxml=test-results/integration-junit.xml
                            """
                        }
                    } else {
                        powershell """
                            docker rm -f ${PG_TEST_CON} 2>\$null
                            docker run -d --name ${PG_TEST_CON} -e POSTGRES_DB=freshmart_test -e POSTGRES_USER=freshmart -e POSTGRES_PASSWORD=freshmart -p 5433:5432 postgres:16-alpine
                            for (\$i = 0; \$i -lt 20; \$i++) {
                                docker exec ${PG_TEST_CON} pg_isready -U freshmart -d freshmart_test 2>\$null
                                if (\$LASTEXITCODE -eq 0) { break }
                                Start-Sleep -Seconds 1
                            }
                        """
                        dir('backend') {
                            bat """
                                if not exist test-results mkdir test-results
                                set TEST_DATABASE_URL=${TEST_DB_URL}
                                .venv\\Scripts\\pytest.exe -m integration -v --junitxml=test-results\\integration-junit.xml
                            """
                        }
                    }
                }
            }
            post {
                always {
                    script {
                        if (isUnix()) {
                            sh "docker rm -f ${PG_TEST_CON} >/dev/null 2>&1 || true"
                        } else {
                            powershell "docker rm -f ${PG_TEST_CON} 2>\$null"
                        }
                    }
                    junit allowEmptyResults: true, testResults: 'backend/test-results/integration-junit.xml'
                }
            }
        }

        stage('SAST Security Scan') {
            steps {
                script {
                    if (isUnix()) {
                        sh 'mkdir -p reports'
                        dir('backend') {
                            sh '''
                                . .venv/bin/activate
                                ruff check app tests
                                bandit -r app -c pyproject.toml -f json -o ../reports/bandit-sast.json
                            '''
                        }
                        sh '''
                            if command -v semgrep >/dev/null 2>&1; then
                                semgrep scan --config .semgrep.yml --config p/owasp-top-ten --error --json -o reports/semgrep-sast.json .
                            else
                                docker run --rm -v "$(pwd):/src" semgrep/semgrep semgrep scan --config /src/.semgrep.yml --error --json -o /src/reports/semgrep-sast.json /src
                            fi
                        '''
                    } else {
                        bat 'if not exist reports mkdir reports'
                        dir('backend') {
                            bat '''
                                .venv\\Scripts\\ruff.exe check app tests
                                .venv\\Scripts\\bandit.exe -r app -c pyproject.toml -f json -o ..\\reports\\bandit-sast.json
                            '''
                        }
                    }
                }
            }
            post {
                always {
                    archiveArtifacts artifacts: 'reports/*.json', allowEmptyArchive: true
                }
            }
        }

        stage('Build Docker Images') {
            steps {
                script {
                    if (isUnix()) {
                        sh """
                            docker build -t ${API_IMAGE} -t freshmart-api:latest ./backend
                            docker build -t ${WEB_IMAGE} -t freshmart-web:latest ./frontend
                        """
                    } else {
                        bat """
                            docker build -t ${API_IMAGE} -t freshmart-api:latest ./backend
                            docker build -t ${WEB_IMAGE} -t freshmart-web:latest ./frontend
                        """
                    }
                }
            }
        }

        stage('Deploy to System') {
            when {
                expression { return !params.SKIP_DEPLOY }
            }
            steps {
                script {
                    if (params.DEPLOY_TARGET == 'compose') {
                        if (isUnix()) {
                            sh "API_IMAGE=${API_IMAGE} WEB_IMAGE=${WEB_IMAGE} APP_VERSION=${APP_VERSION} WEB_PORT=${WEB_PORT} ./scripts/deploy-compose.sh"
                        } else {
                            powershell "./scripts/deploy-compose.ps1 -ApiImage ${API_IMAGE} -WebImage ${WEB_IMAGE} -AppVersion ${APP_VERSION}"
                        }
                    } else if (params.DEPLOY_TARGET == 'kubernetes') {
                        if (isUnix()) {
                            sh "./scripts/minikube-deploy.sh ${APP_VERSION}"
                        } else {
                            powershell "./scripts/minikube-deploy.ps1 -Version ${APP_VERSION}"
                        }
                    } else if (params.DEPLOY_TARGET == 'helm') {
                        if (isUnix()) {
                            sh "./scripts/helm-deploy.sh ${APP_VERSION}"
                        } else {
                            powershell "./scripts/helm-deploy.ps1 -Version ${APP_VERSION}"
                        }
                    }
                }
            }
        }
    }

    post {
        success {
            echo "FreshMart pipeline succeeded for build ${env.BUILD_NUMBER} (${APP_VERSION})."
        }
        failure {
            echo "FreshMart pipeline failed for build ${env.BUILD_NUMBER}. Check test and SAST reports."
        }
    }
}
