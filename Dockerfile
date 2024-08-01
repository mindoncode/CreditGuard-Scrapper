FROM python:3.10-slim

WORKDIR /usr/src/app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY app/ ./

EXPOSE 80

CMD ["sh","-c","cd IdentityIQ/ && scrapyd-deploy default && cd .. && cd privacyguard/ && scrapyd-deploy default && cd .. && cd smartcredit/ && scrapyd-deploy default && cd .. && uvicorn main:app --host 0.0.0.0 --port 80"]
