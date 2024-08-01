
import random
import scrapy
from scrapy_playwright.page import PageMethod
import json
from scrapy.utils.defer import maybe_deferred_to_future

class SmartCreditJsonFileSpider(scrapy.Spider):
    name = "smart_credit_json_file"
    allowed_domains = ["smartcredit.com", "consumerconnect.tui.transunion.com"]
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


    def start_requests(self):
        yield scrapy.Request(url="https://www.smartcredit.com/login/",
                    callback=self.parse_login,
                    errback= self.err_login,
                    meta={
                        "playwright": True,
                        "playwright_context": "awesome_context",
                        "playwright_include_page": True,
                        "playwright_page_methods": [
                            PageMethod("wait_for_load_state", "load")
                        ],
                    },
        )

    async def err_login(self, failure):
        self.logger.exception(failure.value)

    async def parse_login(self, response):
        print("parse_login")

        csrf = response.xpath('//input[@name="_csrf"]/@value').get()
        loginType = response.xpath('//input[@name="loginType"]/@value').get()
        form_data = {
            "_csrf": csrf,
            "loginType": loginType,
            "j_username": self.username,
            "j_password": self.password,
            }
        url = "https://www.smartcredit.com/login"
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


    async def parse_auth(self, response):
        print("parse_auth")
        url = "https://www.smartcredit.com/member/credit-report/smart-3b/"

        yield scrapy.Request(url=url,
            callback=self.parse_CreditReport,
            errback= self.err_CreditReport,
            meta={
                "playwright": True,
                "playwright_context": "awesome_context",
                "playwright_include_page": True,
                "playwright_page_methods": [
                    PageMethod("wait_for_load_state", "load")
                ],
                "handle_httpstatus_all": True
            },
        )


    def random_last_three(self):
        base_string = "1724902783175"
        random_suffix = ''.join(str(random.randint(0, 9)) for _ in range(3))
        return base_string[:-3] + random_suffix


    async def extract_json_obj(self, response, cookies):
        item = {}
        headers = {
            'Host': 'consumerconnect.tui.transunion.com',
            'Sec-Ch-Ua': '"Not)A;Brand";v="99", "Google Chrome";v="127", "Chromium";v="127"',
            'Sec-Ch-Ua-Mobile': '?0',
            'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/127.0.0.0 Safari/537.36',
            'Sec-Ch-Ua-Platform': '"Linux"',
            'Accept': '*/*',
            'Sec-Fetch-Site': 'cross-site',
            'Sec-Fetch-Mode': 'no-cors',
            'Sec-Fetch-Dest': 'script',
            'Referer': 'https://www.smartcredit.com/',
            'Accept-Language': 'en-US,en;q=0.9,ur;q=0.8,af;q=0.7',
        }
        needed_cookies = ['ASP.NET_SessionId']
        cookies = {cookie['name']:cookie['value'] for cookie in cookies if cookie['name'] in needed_cookies}
        pdt_token = response.xpath("//div[@id='smartcredit-app']/@data-token").get()
        url = f"https://consumerconnect.tui.transunion.com/dsply.aspx?pdt={pdt_token}&xsl=CC2CONSUMERDIRECT_GENERIC_JSON&jsonp_callback=jsonp_callback&_={self.random_last_three()}"
        
        try:
            response = await maybe_deferred_to_future(self.crawler.engine.download(scrapy.Request(url, cookies=cookies, headers=headers)))
        except Exception as ex:
            self.logger.exception(ex)
        else:
            if 'BundleComponents' in response.text:
                text_data = response.text
                cleaned_json = text_data.split( '(', 1 )[-1]
                cleaned_json = cleaned_json.rsplit( ')', 1 )[0]
                item = json.loads(cleaned_json) 
            else:
                self.logger.info("Not a valid response from smartcredit")
        finally:
            return item
    

    async def err_dashboard(self, failure):
        self.logger.exception(failure.value)


    async def parse_CreditReport(self, response):
        page = response.meta['playwright_page']
        cookies = await page.context.cookies()
        item = await self.extract_json_obj(response, cookies)
        self.logger.info(item)
        return item

    async def err_CreditReport(self, failure):
        self.logger.exception(failure.value)


