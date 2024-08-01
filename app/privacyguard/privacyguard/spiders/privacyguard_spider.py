from hashlib import md5
from typing import Iterable
import scrapy

from scrapy_playwright.page import PageMethod

from scrapy.selector import Selector  


class PrivacyguardSpider(scrapy.Spider):
    name = "privacyguard"
    # allowed_domains = ["privacyguard.com"]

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
        print("parse")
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
        url="https://www.privacyguard.com/secure/Signin.aspx"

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
            "signin_password": password[0:10], # password is max 10 characters
            "ssnLast4Digits": ssnLast4Digits,
            "signin_submit": "Login",
            "xAuthToken": xAuthToken,
            "authToken": authToken
            }
        url = "https://www.privacyguard.com/secure/Signin.aspx"
        headers={'Content-Type':'application/x-www-form-urlencoded'}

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
            },
        )
        await page.close()  # Always close the page when done

    async def err_dashboard(self, failure):
        if failure.status == "302":
            yield scrapy.Request(url="https://www.privacyguard.com/", 
                                 dont_filter=True,
                                 callback=self.parse_Dashboard)
        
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

        # order_sent = page.locator("#order-sent")
        # await order_sent.wait_for()

        # # wait for 1 second
        # await page.wait_for_timeout(1000)

        content = await page.content()  # Retrieve the content after page is loaded
        new_response = Selector(text=content)


        json_data = {}
        json_data["general_info"] = self.get_general_info(new_response)

        sections = new_response.xpath('//div[@id="credit-report-accordion"]/div')
        for section in sections:
            section_title = section.xpath('.//h4/text()').get().strip()
            section_title = self.clean_name(section_title)

            section_data = self.get_section_data(section)
            json_data[section_title] = section_data

        if json_data:
            personal_info = json_data.get("personal_information", {}).get("personal_information", {})
            if personal_info:
                personal_info["Experian"].update({
                    "score": new_response.xpath("//span[@id='experian-value']/text()").get(),
                })
                personal_info["TransUnion"].update({
                    "score": new_response.xpath("//span[@id='transunion-value']/text()").get(),
                })
                personal_info["Equifax"].update({
                    "score": new_response.xpath("//span[@id='equifax-value']/text()").get(),
                })
                personal_info['risk_factors'] = self.get_factors(new_response)
                json_data['personal_information']['personal_information'] = personal_info

        yield json_data
        await page.close()  # Always close the page when done
        

    def get_general_info(self, new_response):
        report_date = new_response.xpath('//span[@class="credit-report-date"]/text()').get()
        report_date = report_date.strip() if report_date else 'n/a'
        return {
            'name': new_response.xpath('//*[@class="report-header-text"]/text()').get('').split("as of")[0].strip(),
            'reference': md5(new_response.xpath("//span[@class='credit-report-date']/text()").get('').encode()).hexdigest(),
            'report_date': report_date,
        }


    def get_section_data(self, section):
        section_json = {}
        tables = section.xpath('.//table')
        for table in tables:
            table_type = self.get_table_type(table)
            table_name = self.get_table_name_in_camel_case(table)

            if table_type == 'skip':
                section_json[table_name] = 'No data'
                return section_json
            
            if table_type == 'table_with_headers':
                section_json[table_name] = self.table_with_headers__to_json(table, table_name)
                # section_json[table_name]['original_account_name'] = self.get_original_table_name(table)
                main_table_name = table_name

            elif table_type == 'table_with_addr_history':
                table_name = table.xpath('.//caption/text()').get()
                table_name = self.clean_name(table_name)
                section_json[main_table_name][table_name] = self.table_with_addr_history__to_json(table)
                # section_json[table_name]['original_account_name'] = self.get_original_table_name(table)

        return section_json


    def table_with_headers__to_json(self, table, t_name):
        json_table = {}
        headers = []
        headers = table.xpath('.//thead//th[@class]/img/@alt').getall()
        headers = [header.strip() for header in headers if header.strip()]
        for row in table.xpath('./tbody/tr'):
            name = row.xpath('.//th/text()').get()
            name = self.clean_name(name)
            if name == "responsibility":
                name = "bureau_code"
            elif name == "remarks":
                name = "comments"
            elif name == "account":
                name = "account_#"
            for index, header in enumerate(headers):
                json_table[header] = {} if header not in json_table.keys() else json_table[header]

                cell_data_unformatted = row.xpath('.//td')[index]
                cell_data = [data.strip() for data in cell_data_unformatted.xpath('.//text()').getall() if data.strip()]

                cell_data = [" ".join(data.split()) for data in cell_data]
                cell_data = ' '.join(cell_data)

                if name == "last_reported":
                    json_table[header]["last_active"] = ""
                json_table[header][name] = cell_data.replace("-","")
        if 'account_' in t_name:
            for header in headers:
                json_table[header]['date_of_last_payment'] = ""
                json_table[header]['date_last_active'] = ""
                json_table[header]['account_type___detail'] = ""
                json_table[header]['no._of_months_(terms)'] = ''
        return json_table
    
    
    def table_with_addr_history__to_json(self, table):
        json_table = []


        months = table.xpath('./tbody/tr[2]/th/abbr/@title').getall()
        months = [self.clean_name(cell) for cell in months]

        years = []
        for cell in table.xpath('./tbody/tr[1]/th'):
            if cell.xpath('.//text()').get():
                year = cell.xpath('.//text()').get()
                colspan = int(cell.xpath('.//@colspan').get())
                years = years + ([year] * colspan)

    
        for column_number in range(len(months)):

            column_data = {}
            for index, cell in enumerate(table.xpath(f'.//td[contains(@class,"text-center")][{column_number+1}]')):
    
                name = table.xpath('.//th[@scope="row"]/span[@class="desktop-only"]/text()').getall()[index]
                name = self.clean_name(name)
                column_data["month"] = months[column_number]
                column_data["year"] = years[column_number]
                column_data[name] = cell.xpath('.//text()').get().strip()
        
            json_table.append(column_data)

        return json_table
    

    def get_table_type(self, table):
        if "table-striped" in table.attrib["class"]:
            table_type = 'table_with_headers'
        elif "revolving-credit-table" in table.attrib["class"]:
            table_type = 'table_with_addr_history'
        elif len(table.xpath('.//tbody//td'))==1:
            table_type = 'skip'
        else:
            table_type = 'Unknown'
        return table_type


    def clean_name(self, string):
        return string.strip().replace(':','').replace(' / ','_').replace(' ','_').replace('-','_').replace('/','_').lower()
    

    def get_table_name_in_camel_case(self, table):
        table_name = table.xpath('.//th/text()').get()
        table_name = self.clean_name(table_name)
        return table_name
    

    def get_original_table_name(self, table):
        table_name = table.xpath('.//th/text()').get()
        return table_name


    def get_factors(self, response):
        factors = {
            "Experian": " [-] [+] ".join(response.xpath("//div[@id='experian-score-factors']/ul/li[contains(@class, 'negative')]/text()").getall()).lstrip(" [-] [+] "),
            "TransUnion": " [-] [+] ".join(response.xpath("//div[@id='transunion-score-factors']/ul/li[contains(@class, 'negative')]/text()").getall()).lstrip(" [-] [+] "),
            "Equifax": " [-] [+] ".join(response.xpath("//div[@id='equifax-score-factors']/ul/li[contains(@class, 'negative')]/text()").getall()).lstrip(" [-] [+] ")
        }
        return factors