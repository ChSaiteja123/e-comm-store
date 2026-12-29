pipeline {
    agent any

    environment {
        IMAGE_NAME = "mana-ouri-sarukulu"
        IMAGE_TAG = "${env.BUILD_NUMBER ?: 'latest'}"
    }

    stages {
        stage('Checkout') {
            steps {
                git url: 'https://github.com/ChSaiteja123/e-comm-store.git', branch: 'main'
            }
        }

        stage('Setup') {
            steps {
                sh '''
                    docker run --rm \
                        -v "$WORKSPACE:/app" \
                        -w /app \
                        python:3.12-slim \
                        sh -c "python -m pip install --upgrade pip && python -m pip install -r requirements.txt"
                '''
            }
        }

        stage('Django Check') {
            steps {
                sh '''
                    docker run --rm \
                        -v "$WORKSPACE:/app" \
                        -w /app \
                        python:3.12-slim \
                        sh -c "python -m pip install -r requirements.txt && python manage.py check"
                '''
            }
        }

        stage('Tests') {
            steps {
                sh '''
                    docker run --rm \
                        -v "$WORKSPACE:/app" \
                        -w /app \
                        python:3.12-slim \
                        sh -c "python -m pip install -r requirements.txt && python manage.py test store"
                '''
            }
        }

        stage('Build Docker Image') {
            steps {
                sh 'docker build -f dockerfile -t ${IMAGE_NAME}:${IMAGE_TAG} .'
            }
        }

        stage('Tag Docker Image') {
            steps {
                sh 'docker tag ${IMAGE_NAME}:${IMAGE_TAG} ${IMAGE_NAME}:latest'
            }
        }

        stage('Run Container') {
            steps {
                sh '''
                    CONTAINER_NAME="${IMAGE_NAME}-${BUILD_NUMBER}"
                    docker run --detach \
                        --name "$CONTAINER_NAME" \
                        --publish 8000:8000 \
                        "${IMAGE_NAME}:${IMAGE_TAG}"

                    for attempt in $(seq 1 30); do
                        if docker exec "$CONTAINER_NAME" python -c \
                            'import urllib.request; urllib.request.urlopen("http://0.0.0.1:8000/", timeout=2)' \
                            >/dev/null 2>&1; then
                            echo "Application is responding in container $CONTAINER_NAME"
                            exit 0
                        fi
                        sleep 2
                    done

                    docker logs "$CONTAINER_NAME"
                    echo "Application did not become ready in container $CONTAINER_NAME"
                    exit 1
                '''
            }
        }
    }

    post {
        success {
            echo "Docker image ${IMAGE_NAME}:${IMAGE_TAG} built successfully"
        }
        failure {
            echo 'Jenkins pipeline failed'
        }
        always {
            sh '''
                CONTAINER_NAME="${IMAGE_NAME}-${BUILD_NUMBER}"
                if docker container inspect "$CONTAINER_NAME" >/dev/null 2>&1; then
                    docker container rm --force "$CONTAINER_NAME"
                else
                    echo "No application container to remove"
                fi
            '''
        }
    }
}
