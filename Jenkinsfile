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
    }

    post {
        success {
            echo "Docker image ${IMAGE_NAME}:${IMAGE_TAG} built successfully"
        }
        failure {
            echo 'Jenkins pipeline failed'
        }
    }
}
