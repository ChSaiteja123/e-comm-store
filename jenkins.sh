sudo apt update
sudo apt upgrade -y

 
sudo apt install fontconfig openjdk-21-jre -y
java -version

sudo mkdir -p /etc/apt/keyrings

sudo wget -O /etc/apt/keyrings/jenkins-keyring.asc \
https://pkg.jenkins.io/debian-stable/jenkins.io-2026.key
   
echo "deb [signed-by=/etc/apt/keyrings/jenkins-keyring.asc] https://pkg.jenkins.io/debian-stable binary/" | sudo tee /etc/apt/sources.list.d/jenkins.list
 
sudo apt update
 
sudo apt install jenkins -y

sudo apt install docker.io


sudo systemctl enable jenkins
sudo systemctl start jenkins
sudo usermod -aG docker jenkins

sudo systemctl status jenkins    


     

 
sudo ufw allow 8080/tcp
sudo ufw status

sudo cat /var/lib/jenkins/secrets/initialAdminPassword
