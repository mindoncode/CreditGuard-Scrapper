import scrapy
import json
from scrapy_playwright.page import PageMethod


class IdentIqJsonFileSpider(scrapy.Spider):
    name = "ident_iq_json_file"
    allowed_domains = ["identityiq.com", "consumerconnect.tui.transunion.com"]
    start_urls = ["https://www.identityiq.com/"]
    json_data = []

    def __init__(self,
                 user_id: str,
                 http_user: str,
                 http_pass: str,
                 last_four_digits: str,
                 *args,
                 **kwargs
                 ):
        super().__init__(*args, **kwargs)
        self.user_id = user_id
        self.username = http_user
        self.password = http_pass
        self.last_four_digits = last_four_digits

    # Uncomment for local testing
    # scrapy crawl ident_iq -a last_four_digits="xxxx" -a http_user="xxxxxxx" -a http_pass="xxxxxxxx"
    # from dotenv import load_dotenv
    # import os
    # import time
    # load_dotenv()
    # AWS_ACCESS_KEY_ID = os.environ.get("AWS_ACCESS_KEY_ID")
    # AWS_SECRET_ACCESS_KEY = os.environ.get("AWS_SECRET_ACCESS_KEY")
    # AWS_S3_BUCKET_NAME = os.environ.get("AWS_S3_BUCKET_NAME")
    # AWS_REGION_NAME = os.environ.get("AWS_REGION_NAME")
    # class Identity_iq_user:
    #     user_id = "user_id"
    # identity_iq_user = Identity_iq_user()
    # current_time = time.time() * 1000
    # output_file_path = f"s3://{AWS_S3_BUCKET_NAME}/credit-reports/{identity_iq_user.user_id}/IdentityIQ/{current_time}_json_file.json"
    
    # feeds = { f'{output_file_path}': { 'format': 'json', 'encoding': 'utf8', 'store_empty': False, 'indent': 4, } }
    # custom_settings = {
    #     "FEEDS": json.dumps(feeds),
    # 	"AWS_ACCESS_KEY_ID": AWS_ACCESS_KEY_ID,
	#     "AWS_SECRET_ACCESS_KEY": AWS_SECRET_ACCESS_KEY
    # }

    def parse(self, response):
        yield scrapy.Request(url="https://member.identityiq.com/", callback=self.parse_login)

    def parse_login(self, response):
        form_data = {
            "username": self.username,
            "password": self.password
            }

        url = "https://member.identityiq.com/RedesignLogin.aspx/auth"
        yield scrapy.Request( url, method='POST', 
                            callback=self.parse_auth,
                            body=json.dumps(form_data), 
                            headers={'Content-Type':'application/json'} )


    def parse_auth(self, response):
        # in case of bad user name or password the response is 
        # {"d":"{\"RedirectUrl\":null,\"ErrorMessage\":\"invalid_username_or_password\"}"}
        response_json = json.loads(json.loads(response.text)["d"])
        if response_json.get("ErrorMessage") is not None:
            self.logger.error(response_json)
            yield {"ErrorMessage": response_json}
            return

        # response.body should be b'{"d":"{\\"RedirectUrl\\":\\"security-question\\",\\"ErrorMessage\\":null}"}'
        form_data = {}

        url = "https://member.identityiq.com/SecurityQuestions.aspx/Initialize"
        yield scrapy.Request( url, method='POST', 
                            callback=self.parse_SecurityQuestions_Initialize,
                            body=json.dumps(form_data), 
                            headers={'Content-Type':'application/json'} )
        

    def parse_SecurityQuestions_Initialize(self, response):
        print("parse_SecurityQuestions_Initialize")
        # response.body should be b'{"d":"{}"}'
        form_data = {}

        url = "https://member.identityiq.com/SecurityQuestions.aspx/GetSecurityQuestion"
        yield scrapy.Request( url, method='POST', 
                            callback=self.parse_SecurityQuestions_GetSecurityQuestion,
                            body=json.dumps(form_data), 
                            headers={'Content-Type':'application/json'} )


    def parse_SecurityQuestions_GetSecurityQuestion(self, response):
        # response.body should be b'{"d":"{\\"SecurityQuestion\\":\\"Last four digits of your SSN?\\"}"}'
        form_data = {"userSecurityAnswer": self.last_four_digits}

        url = "https://member.identityiq.com/SecurityQuestions.aspx/SubmitSecurityAnswer"
        yield scrapy.Request( url, method='POST', 
                            callback=self.parse_SecurityQuestions_SubmitSecurityAnswer, 
                            body=json.dumps(form_data), 
                            headers={'Content-Type':'application/json'} )
 

    def parse_SecurityQuestions_SubmitSecurityAnswer(self, response):
        # in case of bad security key the response is 
        # {"d":"{\\"ErrorMessage\\":\\"Invalid Secret Answer\\"}"}
        response_json = json.loads(json.loads(response.text)["d"])
        if response_json.get("ErrorMessage") is not None:
            self.logger.error(response_json)
            yield {"ErrorMessage": response_json}
            return
        
        # response.body should be b'{"d":"{\\"RedirectUrl\\":\\"Dashboard.aspx\\"}"}'
        url = "https://member.identityiq.com/Dashboard.aspx"
        yield scrapy.Request( url, method='GET', 
                            callback=self.parse_Dashboard,
                            )


    def parse_Dashboard(self, response):
        url = "https://member.identityiq.com/CreditReport.aspx"
        yield scrapy.Request( url, method='GET', 
                    callback=self.parse_CreditReport, 
                    meta=dict(
                        playwright=True,
                        playwright_include_page=True,
                        playwright_page_methods=[
                            PageMethod("wait_for_load_state", "load"),
                            PageMethod("wait_for_selector", 'a[onclick="downloadCreditReport()"]'),
                            PageMethod("wait_for_selector", "div#CreditScore"),
                            PageMethod("wait_for_selector", "div#AccountHistory"),
                            PageMethod("evaluate", "window.scrollBy(0, document.body.scrollHeight)"),
                            PageMethod("wait_for_selector", "div#CreditorContacts"),
                            ],
                        playwright_page_event_handlers= {
                            "response": "handle_response",
                        },
                        handle_httpstatus_all=True

                        )
                    )
        

    async def handle_response(self, response) -> None:
        if 'consumerconnect.tui.transunion.com/dsply.aspx' in response.url:
            print(f"Received response with URL {response.url}")

            text_data = await response.text()
            # remove "JSON_CALLBACK(" from the beginning and ")" from the end of text_data
            self.json_data = json.loads(text_data.replace("JSON_CALLBACK(","")[0:-1]) 


    async def parse_CreditReport(self, response):
        self.logger.info(self.json_data)
        yield self.json_data