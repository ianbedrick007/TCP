## SSL INSTALLATION INSTRUCTIONS

1. Install OpenSSL if not already installed. On Ubuntu/Debian:

   sudo apt-get install openssl
   
   on Windows, winget install OpenSSL
 
2. Generate SSL certificates and place them in `certs/`.

   openssl req -x509 -nodes -days 365 -newkey rsa:2048 -keyout certs/key.pem -out certs/cert.pem -subj "//CN=ALGOSCIENCES" -addext "subjectAltName=IP:127.0.0.1"

3. Test the SSL connection to ensure it's working properly.

   openssl s_client -connect 127.0.0.1:8081 -quiet