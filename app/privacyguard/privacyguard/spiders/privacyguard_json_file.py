import json
from typing import Iterable
import scrapy

from scrapy_playwright.page import PageMethod

from scrapy.selector import Selector
from hashlib import md5


class PrivacyguardSpider(scrapy.Spider):
    name = "privacyguard_json_file"
    # allowed_domains = ["privacyguard.com"]
    credit_report_json_data = []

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


    def start_requests(self) -> Iterable[scrapy.Request]:
        url = "https://www.privacyguard.com/"
        yield scrapy.Request(url=url,
                             callback=self.parse,
                             meta={
                                 "playwright": True,
                                 "playwright_context": "awesome_context",
                                 "playwright_include_page": True,
                                 "playwright_page_methods": [
                                     PageMethod("wait_for_load_state", "load")
                                 ],
                             },
                             )

    async def parse(self, response):
        print(f"parse {self.username}")
        page = response.meta["playwright_page"]
        yield scrapy.Request(url="https://www.privacyguard.com/secure/Signin.aspx",
                             callback=self.parse_login,
                             meta={
                                 "playwright": True,
                                 "playwright_context": "awesome_context",
                                 "playwright_include_page": True,
                                 "playwright_page_methods": [
                                     PageMethod("wait_for_load_state", "load")
                                 ],
                             },
                             )
        await page.close()  # Always close the page when done

    async def parse_login(self, response):
        print("parse_login")

        page = response.meta["playwright_page"]
        content = await page.content()  # Retrieve the content after all scrolling
        # Do something with the content or extract data
        new_response = Selector(text=content)
        authToken = new_response.xpath('//input[@name="authToken"]/@value').get()

        authToken = new_response.xpath('//input[@name="authToken"]/@value').get()
        xAuthToken = new_response.xpath('//input[@name="xAuthToken"]/@value').get()
        flowState = new_response.xpath('//input[@name="__FlowState__"]/@value').get()
        fspayload = new_response.xpath('//input[@name="__fspayload"]/@value').get()
        username = self.username
        form_data = {
            "__FlowState__": flowState,
            "__fspayload": fspayload,
            "signin_username": username,
            "signin_submit": "Continue",
            "xAuthToken": xAuthToken,
            "authToken": authToken
        }
        self.logger.info(form_data)
        url = "https://www.privacyguard.com/secure/Signin.aspx"

        yield scrapy.FormRequest(
            url=url,
            formdata=form_data,
            callback=self.parse_auth,
            errback=self.err_dashboard,
            meta={
                "playwright": True,
                "playwright_context": "awesome_context",
                "playwright_include_page": True,
                "playwright_page_methods": [
                    PageMethod("wait_for_load_state", "load")
                ],
            },
        )
        await page.close()  # Always close the page when done

    async def parse_auth(self, response):
        print("parse_auth")

        validation_error = response.xpath('//div[@id="signInDetails"]//*[@class="validateError"]/text()').get()
        if validation_error:
            yield {
                "Error": validation_error.strip()
            }
            return

        page = response.meta["playwright_page"]
        content = await page.content()  # Retrieve the content after all scrolling
        # Do something with the content or extract data
        new_response = Selector(text=content)
        authToken = new_response.xpath('//input[@name="authToken"]/@value').get()

        authToken = new_response.xpath('//input[@name="authToken"]/@value').get()
        xAuthToken = new_response.xpath('//input[@name="xAuthToken"]/@value').get()
        flowState = new_response.xpath('//input[@name="__FlowState__"]/@value').get()
        fspayload = new_response.xpath('//input[@name="__fspayload"]/@value').get()
        # username = self.username
        password = self.password
        ssnLast4Digits = self.last_four_digits
        form_data = {
            "__FlowState__": flowState,
            "__fspayload": fspayload,
            "signin_password": password[0:10],  # password is max 10 characters
            "ssnLast4Digits": ssnLast4Digits,
            "signin_submit": "Login",
            "xAuthToken": xAuthToken,
            "authToken": authToken
        }
        url = "https://www.privacyguard.com/secure/Signin.aspx"
        headers = {'Content-Type': 'application/x-www-form-urlencoded'}

        yield scrapy.FormRequest(
            url=url,
            formdata=form_data,
            callback=self.parse_Dashboard,
            errback=self.err_dashboard,
            meta={
                "playwright": True,
                "playwright_context": "awesome_context",
                "playwright_include_page": True,
                "playwright_page_methods": [
                    PageMethod("wait_for_load_state", "load")
                ],
                "playwright_page_event_handlers": {
                    "response": "handle_response",
                },
                "handle_httpstatus_all": True
            },
        )
        await page.close()  # Always close the page when done

    async def err_dashboard(self, failure):
        if failure.status == "302":
            yield scrapy.Request(url="https://www.privacyguard.com/",
                                 dont_filter=True,
                                 callback=self.parse_Dashboard)

    async def handle_response(self, response):
        if 'imc-us3.csid.co/pd/sc/ecs-credit-product-display/report-raw/' in response.url:
            text_data = await response.text()
            cleaned_json = text_data.split('(', 1)[-1]
            cleaned_json = cleaned_json.rsplit(')', 1)[0]
            self.credit_report_json_data = json.loads(cleaned_json)

    async def parse_Dashboard(self, response):
        print("parse_Dashboard")

        validation_error = response.xpath('//div[@id="signInDetails"]//*[@class="validateError"]/text()').get()
        if validation_error:
            yield {
                "Error": validation_error.strip()
            }
            return

        page = response.meta["playwright_page"]

        await page.click("//a[text()='View Full Report']")

        await page.wait_for_load_state()

        submit_btn = await page.locator("//input[@name='SaveChanges']").count()
        if submit_btn:
            await page.click("//input[@name='SaveChanges']")
        await page.wait_for_load_state("domcontentloaded")

        await page.close()  # Always close the page when done
        yield {"raw": self.credit_report_json_data}
