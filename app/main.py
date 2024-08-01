import time
import os
import json
from typing import Dict
from scrapyd_api import ScrapydAPI
from fastapi import FastAPI, HTTPException

from models import *
from validator import IdentityIqValidator, PrivacyGuardValidator, SmartCreditValidator


AWS_ACCESS_KEY_ID = os.environ.get("AWS_ACCESS_KEY_ID")
AWS_SECRET_ACCESS_KEY = os.environ.get("AWS_SECRET_ACCESS_KEY")
AWS_S3_BUCKET_NAME = os.environ.get("AWS_S3_BUCKET_NAME")
AWS_REGION_NAME = os.environ.get("AWS_REGION_NAME")
SCRAPYD_USER = os.environ.get("SCRAPYD_USER")
SCRAPYD_PASS = os.environ.get("SCRAPYD_PASS")

scrapyd = ScrapydAPI('http://scrapyd:6800', auth=(SCRAPYD_USER, SCRAPYD_PASS))


app = FastAPI()


@app.get("/")
async def root():
    return {"message": "success", "version": "1.1.0"}


@app.post("/identity-iq")
async def identity_iq_scraper(identity_iq_user: IdentityIqUser) -> str:
    print(identity_iq_user)

    current_time = time.time() * 1000
    output_file_path = f"s3://{AWS_S3_BUCKET_NAME}/credit-reports/{identity_iq_user.user_id}/IdentityIQ/{current_time}_report.json"
    # output_file_path = f"./scraper-output/{identity_iq_user.user_id}/IdentityIQ/{current_time}_report.json"

    feeds = { f'{output_file_path}': { 'format': 'json', 'encoding': 'utf8', 'store_empty': False, 'indent': 4, } }
    settings = { "FEEDS": json.dumps(feeds), "AWS_ACCESS_KEY_ID": AWS_ACCESS_KEY_ID,
                 "AWS_SECRET_ACCESS_KEY": AWS_SECRET_ACCESS_KEY }
    if identity_iq_user.member_token:
        job_id = scrapyd.schedule(
            'IdentityIQ', 'ident_iq_access_token', settings=settings, user_id=identity_iq_user.user_id,
            member_token=identity_iq_user.member_token, base_url=os.environ.get("IDIQ_BASE_URL"), order_new_report=identity_iq_user.order_new_report
        )
        print(f'Scheduled job with ID: {job_id}')
        return f'IDIQ through access point Done! Scheduled job with ID: {job_id}'

    if identity_iq_user.username and identity_iq_user.password and identity_iq_user.last_four_digits:
        job_id = scrapyd.schedule(
                'IdentityIQ', 'ident_iq', settings = settings, user_id = identity_iq_user.user_id,
                http_user = identity_iq_user.username, http_pass = identity_iq_user.password,
                last_four_digits = identity_iq_user.last_four_digits
        )

        print(f'Scheduled job with ID: {job_id}')
        return f'IDIQ Done! Scheduled job with ID: {job_id}'

    raise HTTPException(status_code=400, detail="Invalid input. Please provide either a member token or a combination of username, password, and ssn.")


@app.post("/identity-iq-json-file")
async def identity_iq_json_file(identity_iq_user: IdentityIqUser) -> str:
    print(identity_iq_user)

    current_time = time.time() * 1000
    output_file_path = f"s3://{AWS_S3_BUCKET_NAME}/credit-reports/{identity_iq_user.user_id}/IdentityIQ/{current_time}_json_file.json"

    feeds = { f'{output_file_path}': { 'format': 'json', 'encoding': 'utf8', 'store_empty': False, 'indent': 4, } }
    settings = { "FEEDS": json.dumps(feeds), "AWS_ACCESS_KEY_ID": AWS_ACCESS_KEY_ID,
                 "AWS_SECRET_ACCESS_KEY": AWS_SECRET_ACCESS_KEY }
    if identity_iq_user.member_token:
        job_id = scrapyd.schedule(
            'IdentityIQ', 'ident_iq_access_token', settings=settings, user_id=identity_iq_user.user_id,
            member_token=identity_iq_user.member_token, base_url=os.environ.get("IDIQ_BASE_URL"), order_new_report=identity_iq_user.order_new_report
        )
        print(f'Scheduled job with ID: {job_id}')
        return f'IDIQ through access point Done! Scheduled job with ID: {job_id}'

    if identity_iq_user.username and identity_iq_user.password and identity_iq_user.last_four_digits:
        job_id = scrapyd.schedule(
                'IdentityIQ', 'ident_iq_json_file', settings = settings, user_id = identity_iq_user.user_id,
                http_user = identity_iq_user.username, http_pass = identity_iq_user.password,
                last_four_digits = identity_iq_user.last_four_digits
        )

        print(f'Scheduled job with ID: {job_id}')
        return f'IDIQ json file scraper Done! Scheduled job with ID: {job_id}'

    raise HTTPException(status_code=400, detail="Invalid input. Please provide either a member token or a combination of username, password, and ssn.")



@app.post("/privacy-guard")
async def privacyguard_spider(privacy_guard_user: PrivacyGuardUser) -> str:
    print(privacy_guard_user)

    current_time = time.time() * 1000
    output_file_path = f"s3://{AWS_S3_BUCKET_NAME}/credit-reports/{privacy_guard_user.user_id}/privacy-guard/{current_time}_report.json"

    feeds = { f'{output_file_path}': { 'format': 'json', 'encoding': 'utf8', 'store_empty': False, 'indent': 4, } }
    settings = { "FEEDS": json.dumps(feeds), "AWS_ACCESS_KEY_ID": AWS_ACCESS_KEY_ID,
                 "AWS_SECRET_ACCESS_KEY": AWS_SECRET_ACCESS_KEY }

    job_id = scrapyd.schedule(
            'privacyguard', 'privacyguard', settings = settings, user_id = privacy_guard_user.user_id,
            http_user = privacy_guard_user.username, http_pass = privacy_guard_user.password,
            last_four_digits = privacy_guard_user.last_four_digits
    )

    print(f'Scheduled job with ID: {job_id}')
    return f'Privacy Guard scraper Done! Scheduled job with ID: {job_id}'


@app.post("/privacy-guard-json-file")
async def privacyguard_json_file(privacyguard_user: PrivacyGuardUser) -> str:
    print(privacyguard_user)

    current_time = time.time() * 1000
    output_file_path = f"s3://{AWS_S3_BUCKET_NAME}/credit-reports/{privacyguard_user.user_id}/privacy-guard/{current_time}_json_file.json"

    feeds = { f'{output_file_path}': { 'format': 'json', 'encoding': 'utf8', 'store_empty': False, 'indent': 4, } }
    settings = { "FEEDS": json.dumps(feeds), "AWS_ACCESS_KEY_ID": AWS_ACCESS_KEY_ID,
                 "AWS_SECRET_ACCESS_KEY": AWS_SECRET_ACCESS_KEY }

    if privacyguard_user.username and privacyguard_user.password and privacyguard_user.last_four_digits:
        job_id = scrapyd.schedule(
                'privacyguard', 'privacyguard_json_file', settings = settings, user_id = privacyguard_user.user_id,
                http_user = privacyguard_user.username, http_pass = privacyguard_user.password,
                last_four_digits = privacyguard_user.last_four_digits
        )

        print(f'Scheduled job with ID: {job_id}')
        return f'Privacy Guard json file scraper Done! Scheduled job with ID: {job_id}'

    raise HTTPException(status_code=400, detail="Invalid input. Please provide a combination of username, password, and ssn.")


@app.post("/smart-credit")
async def smart_credit_scraper(smart_credit_user: SmartCreditUser) -> str:
    print(smart_credit_user)

    current_time = time.time() * 1000
    output_file_path = f"s3://{AWS_S3_BUCKET_NAME}/credit-reports/{smart_credit_user.user_id}/smart-credit/{current_time}_report.json"

    feeds = { f'{output_file_path}': { 'format': 'json', 'encoding': 'utf8', 'store_empty': False, 'indent': 4, } }
    settings = { "FEEDS": json.dumps(feeds), "AWS_ACCESS_KEY_ID": AWS_ACCESS_KEY_ID,
                 "AWS_SECRET_ACCESS_KEY": AWS_SECRET_ACCESS_KEY }

    job_id = scrapyd.schedule(
            'smartcredit', 'smart_credit_spider', settings = settings, user_id = smart_credit_user.user_id,
            http_user = smart_credit_user.username, http_pass = smart_credit_user.password,
            last_four_digits = smart_credit_user.last_four_digits
    )

    print(f'Scheduled job with ID: {job_id}')
    return f'smart_credit_scraper Done! Scheduled job with ID: {job_id}'


@app.post("/smart-credit-json-file")
async def smart_credit_json_file(smart_credit_user: SmartCreditUser) -> str:
    print(smart_credit_user)

    current_time = time.time() * 1000
    output_file_path = f"s3://{AWS_S3_BUCKET_NAME}/credit-reports/{smart_credit_user.user_id}/smart-credit/{current_time}_json_file.json"

    feeds = { f'{output_file_path}': { 'format': 'json', 'encoding': 'utf8', 'store_empty': False, 'indent': 4, } }
    settings = { "FEEDS": json.dumps(feeds), "AWS_ACCESS_KEY_ID": AWS_ACCESS_KEY_ID,
                 "AWS_SECRET_ACCESS_KEY": AWS_SECRET_ACCESS_KEY }

    job_id = scrapyd.schedule(
            'smartcredit', 'smart_credit_json_file', settings = settings, user_id = smart_credit_user.user_id,
            http_user = smart_credit_user.username, http_pass = smart_credit_user.password,
            last_four_digits = smart_credit_user.last_four_digits
    )

    print(f'Scheduled job with ID: {job_id}')
    return f'smart_credit json file scraper Done! Scheduled job with ID: {job_id}'


################ validation endpoints ##################

@app.post("/validate-identity-iq")
async def validate_identity_iq(user: IdentityIqUser) -> Dict:
    validator = IdentityIqValidator(user)
    await validator.validate()
    return dict(status=validator.validation_status)


@app.post("/validate-privacy-guard")
async def validate_privacy_guard(user: PrivacyGuardUser) -> Dict:
    validator = PrivacyGuardValidator(user)
    await validator.validate()
    return dict(status=validator.validation_status)


@app.post("/validate-smart-credit")
async def validate_privacy_guard(user: SmartCreditUser) -> Dict:
    validator = SmartCreditValidator(user)
    await validator.validate()
    return dict(status=validator.validation_status)