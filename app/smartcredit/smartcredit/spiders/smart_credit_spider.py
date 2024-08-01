import random
import scrapy
from scrapy_playwright.page import PageMethod
import json
from scrapy.utils.defer import maybe_deferred_to_future

class SmartCreditSpiderSpider(scrapy.Spider):
    name = "smart_credit_spider"
    # allowed_domains = ["smartcredit.com"]
    # start_urls = ["https://www.smartcredit.com/login/"]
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
        # print("parse_login")
        csrf = response.xpath('//input[@name="_csrf"]/@value').get()
        loginType = response.xpath('//input[@name="loginType"]/@value').get()
        form_data = {
            "_csrf": csrf,
            "loginType": loginType,
            "j_username": self.username,
            "j_password": self.password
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
        # print("parse_auth")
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
                self.credit_report_json_data = json.loads(cleaned_json) 

                item["customer_statement"] = self.get_customer_statement()
                item["personal_information"] = self.get_personal_information()
                item["credit_score"] = self.get_credit_score()
                item["summary"] = self.get_summary()
                item["account_history"] = self.get_account_history()
                item["inquiries"] = self.get_inquiries()
                item["public_information"] = self.get_public_information()
                item["creditor_contacts"] = self.get_creditor_contacts()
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
        item["general_info"] = self.get_general_info(response)
        self.logger.info(item)
        return item
        

    async def err_CreditReport(self, failure):
        self.logger.exception(failure.value)


    def get_general_info(self, response):
        report = response.xpath('//div[@id="smartcredit-app"]/@data-reports').get('').strip()
        report = json.loads(report)

        name = response.xpath('//h1/text()').get('').strip()
        reference = report['reports'][1]['orderId']
        report_date = report['reports'][1]['keyDate']

        return {
            'name': name,
            'reference': reference,
            'report_date': self.format_date(report_date,)
        }


    def get_summary(self):
        # print("get_summary")
        report_summary = {}
        summaries = self.credit_report_json_data["BundleComponents"]["BundleComponent"][-1]["TrueLinkCreditReportType"]["Summary"]
        for summary_node in summaries.values():
            for item in summary_node.items():
                source = item[0]
                if source not in report_summary.keys():
                    report_summary[source] = {}
                values = item[1]
                for value in values.items():
                    report_summary[source][value[0]] = value[1]
        return report_summary


    def get_account_history(self):
        # print("get_account_history")
        report_history = {}
        histories = self.credit_report_json_data["BundleComponents"]["BundleComponent"][-1]["TrueLinkCreditReportType"]["TradeLinePartition"]
        for history_node in histories:

            def get_two_year_payment_history(payStatusHistory, two_year_payment_history):
                if type(payStatusHistory) is not dict :
                    return []
                if "MonthlyPayStatus" not in payStatusHistory.keys():
                    return []
                
                for monthlyPayStatus in payStatusHistory["MonthlyPayStatus"]:
                    date =  monthlyPayStatus["date"]
                    year, month, _day = date.split("-")
                    # print("d")
                    
                    if two_year_payment_history == []:
                        two_year_payment_history.append({
                                "month": month,
                                "year": year,
                                source: monthlyPayStatus["status"]
                            })
                    else:
                        existing_payment_index = None
                        for index, node in enumerate(two_year_payment_history):
                            # print(f"{node["month"]} == {month} and {node["year"]} == {year}")
                            if node["month"] == month and node["year"] == year:
                                existing_payment_index = index
                        if existing_payment_index is not None:
                            two_year_payment_history[existing_payment_index][source] = monthlyPayStatus["status"]
                        else:
                            two_year_payment_history.append({
                                "month": month,
                                "year": year,
                                source: monthlyPayStatus["status"]
                            })
                return two_year_payment_history


            tradeline = history_node["Tradeline"]
            if type(tradeline) is not list:
                tradeline = [tradeline]
            
            creditorName = tradeline[0]["creditorName"]
 
            creditorName_cleaned = self.clean_name(creditorName)
            if creditorName_cleaned not in report_history.keys():
                report_history[creditorName_cleaned] = {}
            else:
                index = [ int(name.split("_")[-1])  for name in report_history.keys() if creditorName_cleaned in name if name.split("_")[-1].isdigit() ]
                index = max(index)+1 if index else 1
                creditorName_cleaned = f"{creditorName_cleaned}_{index}" # make sure creditorName (table name) is unique
                report_history[creditorName_cleaned] = {}

            for creditor_node in tradeline:

                source = creditor_node["Source"]["Bureau"]["abbreviation"]
                if source not in report_history[creditorName_cleaned].keys():
                    report_history[creditorName_cleaned][source] = {}
                
                try:
                    report_history[creditorName_cleaned][source]["account_#"] = creditor_node["accountNumber"]
                except:
                    report_history[creditorName_cleaned][source]["account_#"] = ""
                try:
                    report_history[creditorName_cleaned][source]["account_type"] = history_node["accountTypeAbbreviation"]
                except:
                    report_history[creditorName_cleaned][source]["account_type"] = ""
                try:
                    report_history[creditorName_cleaned][source]["account_type___detail"] = creditor_node["GrantedTrade"]["AccountType"]["abbreviation"]
                except:
                    report_history[creditorName_cleaned][source]["account_type___detail"] = ""
                try:
                    report_history[creditorName_cleaned][source]["bureau_code"] = creditor_node["AccountDesignator"]['abbreviation']
                except:
                    report_history[creditorName_cleaned][source]["bureau_code"] = ""
                try:
                    report_history[creditorName_cleaned][source]["account_status"] = creditor_node["AccountCondition"]["description"]
                except:
                    report_history[creditorName_cleaned][source]["account_status"] = ""
                try:
                    report_history[creditorName_cleaned][source]["monthly_payment"] = creditor_node["GrantedTrade"]["monthlyPayment"]
                except:
                    report_history[creditorName_cleaned][source]["monthly_payment"] = ""
                try:
                    report_history[creditorName_cleaned][source]["date_opened"] = self.format_date(creditor_node["dateOpened"])
                except:
                    report_history[creditorName_cleaned][source]["date_opened"] = ""
                try:
                    report_history[creditorName_cleaned][source]["balance"] = creditor_node["currentBalance"]
                except:
                    report_history[creditorName_cleaned][source]["balance"] = ""
                try:
                    report_history[creditorName_cleaned][source]["no._of_months_(terms)"] = creditor_node["GrantedTrade"]["termMonths"]
                except:
                    report_history[creditorName_cleaned][source]["no._of_months_(terms)"] = ""
                try:
                    report_history[creditorName_cleaned][source]["high_credit"] = ""
                except:
                    report_history[creditorName_cleaned][source]["high_credit"] = ""
                try:
                    report_history[creditorName_cleaned][source]["credit_limit"] = creditor_node["GrantedTrade"]["CreditLimit"]
                except:
                    report_history[creditorName_cleaned][source]["credit_limit"] = ""
                try:
                    report_history[creditorName_cleaned][source]["past_due"] = creditor_node["GrantedTrade"]["amountPastDue"]
                except:
                    report_history[creditorName_cleaned][source]["past_due"] = ""
                try:
                    report_history[creditorName_cleaned][source]["payment_status"] = creditor_node["PayStatus"]["description"]
                except:
                    report_history[creditorName_cleaned][source]["payment_status"] = ""
                try:
                    report_history[creditorName_cleaned][source]["last_reported"] = self.format_date(creditor_node["Source"]["InquiryDate"])
                except:
                    report_history[creditorName_cleaned][source]["last_reported"] = ""
                try:
                    comments = ".".join([remark for remark in creditor_node['Remark'] if remark['customRemark']])
                    report_history[creditorName_cleaned][source]["comments"] = comments if comments else ""
                except:
                    report_history[creditorName_cleaned][source]["comments"] = ""
                try:
                    report_history[creditorName_cleaned][source]["date_last_active"] = self.format_date(creditor_node["dateAccountStatus"])
                except:
                    report_history[creditorName_cleaned][source]["date_last_active"] = ""
                try:
                    report_history[creditorName_cleaned][source]["date_of_last_payment"] = self.format_date(creditor_node["GrantedTrade"]["PayStatusHistory"]["MonthlyPayStatus"][0]["date"])
                except:
                    report_history[creditorName_cleaned][source]["date_of_last_payment"] = ""

                report_history[creditorName_cleaned]["original_account_name"] = creditorName

                if "two_year_payment_history" not in report_history[creditorName_cleaned]:
                    report_history[creditorName_cleaned]["two_year_payment_history"] = []

                report_history[creditorName_cleaned]["two_year_payment_history"] = get_two_year_payment_history(creditor_node["GrantedTrade"]["PayStatusHistory"], report_history[creditorName_cleaned]["two_year_payment_history"])

        return report_history


    def get_public_information(self):
        # print("get_public_information")
        public_information = self.credit_report_json_data["BundleComponents"]["BundleComponent"][-1]["TrueLinkCreditReportType"]["Summary"]["PublicRecordSummary"]
        return public_information


    def get_customer_statement(self):
        # print("get_customer_statement")
        customer_statement = {}
        statements = self.credit_report_json_data["BundleComponents"]["BundleComponent"][-1]["TrueLinkCreditReportType"]["Borrower"]["CreditStatement"]
        for statement_node in statements:
            source = statement_node["Source"]["Bureau"]["abbreviation"]
            if source in customer_statement.keys():
                customer_statement[source] = f"{customer_statement[source]} {statement_node['statement']}"
            else:
                customer_statement[source] = statement_node["statement"]
        return customer_statement


    def get_credit_score(self):
        # print("get_credit_score")
        credit_score = {
            "credit_score": {
                "original_account_name": "Credit Score",
            },
            "risk_factors": {}
        }
        scores = [score for score in self.credit_report_json_data["BundleComponents"]["BundleComponent"] if "CreditScoreType" in score.keys()]

        for score in scores:
            source = score["CreditScoreType"]["Source"]["Bureau"]["abbreviation"]

            credit_score["credit_score"][source] = {
                "credit_score": score["CreditScoreType"]["riskScore"],
                "lender_rank": score["CreditScoreType"]["CreditScoreModel"]["abbreviation"],
                # "score_scale": ""
            }
            if not source in credit_score['risk_factors']:
                credit_score["risk_factors"][source] = ""

            score_factors = score["CreditScoreType"]["CreditScoreFactor"]
            for score_factor in score_factors:
                if score_factor.get('FactorType','') != 'Negative':
                    continue
                factor_text = score_factor["FactorText"]

                if type(factor_text) is list:
                    for obj in factor_text:
                        _text = obj['FactorText']
                        if not 'factor:' in _text:
                            continue
                        _text = _text.replace("factor:","").strip()
                        credit_score['risk_factors'][source] += f"{_text.strip('.')}. [-] [+] "
                elif type(factor_text) == str:
                    credit_score['risk_factors'][source] += f"{factor_text} [-] [+] "

        return credit_score


    def get_inquiries(self):
        # print("get_inquiries")
        parsed_inquiries = []
        inquiries = self.credit_report_json_data["BundleComponents"]["BundleComponent"][-1]["TrueLinkCreditReportType"]["InquiryPartition"]
        for inquiry in inquiries:
            new_inquiry = {
                "creditor_name": inquiry["Inquiry"]["subscriberName"],
                "type_of_business": inquiry["Inquiry"]["IndustryCode"]["abbreviation"],
                "date_of_inquiry": self.format_date(inquiry["Inquiry"]["inquiryDate"]),
                "credit_bureau": inquiry["Inquiry"]["bureau"]
            }
            parsed_inquiries.append(new_inquiry)
        return parsed_inquiries


    def get_creditor_contacts(self):
        # print("get_creditor_contacts")
        creditor_contacts = []
        contracts = self.credit_report_json_data["BundleComponents"]["BundleComponent"][-1]["TrueLinkCreditReportType"]["Subscriber"]
        for contract in contracts:
            address = self.get_address(contract["CreditAddress"])
            new_contract = {
                "creditor_name": contract["name"],
                "address": address,
                "phone_number": contract["telephone"] 
            }
            creditor_contacts.append(new_contract)

        return creditor_contacts


    def get_personal_information(self):
        # print("get_personal_information")
        personal_information = {}
        borrower = self.credit_report_json_data["BundleComponents"]["BundleComponent"][-1]["TrueLinkCreditReportType"]["Borrower"]
        
        for name_node in borrower["BorrowerName"]:
            source = name_node["Source"]["Bureau"]["abbreviation"]
            if source not in personal_information.keys():
                personal_information[source] = {}
                personal_information[source]["credit_report_date"] = ""
                personal_information[source]["former"] = ""
            if name_node["NameType"]["abbreviation"] == "Primary":
                full_name = f"{name_node['Name']['first']} {name_node['Name']['middle']} {name_node['Name']['last']}".replace("  ",' ')
                personal_information[source]["name"] = full_name
            if name_node["NameType"]["abbreviation"] == "Also Known As":
                full_name = f"{name_node['Name']['first']} {name_node['Name']['middle']} {name_node['Name']['last']}".replace("  ",' ')
                personal_information[source].update({"former": full_name})

        for date_of_birth in borrower["Birth"]:
            source = date_of_birth["Source"]["Bureau"]["abbreviation"]
            personal_information[source]["date_of_birth"] = self.format_date(date_of_birth["date"])

        for address in borrower["BorrowerAddress"]:
            source = address["Source"]["Bureau"]["abbreviation"]
            if not personal_information[source].get("current_address"):
                personal_information[source]["current_address"] = self.get_address(address["CreditAddress"])

        for address in borrower["PreviousAddress"]:
            source = address["Source"]["Bureau"]["abbreviation"]
            if not personal_information[source].get("previous_address"):
                personal_information[source]["previous_address"] = self.get_address(address["CreditAddress"])

        for employer in borrower["Employer"]:
            source = employer["Source"]["Bureau"]["abbreviation"]
            if "employers" not in personal_information[source].keys():
                personal_information[source]["employers"] = ''
            if employer["name"]:
                personal_information[source]["employers"] = f"{personal_information[source]['employers']}; {employer['name']}"
            if personal_information[source]["employers"] and personal_information[source]["employers"][0] == ";":
                personal_information[source]["employers"] = personal_information[source]["employers"][1:].strip()

        return personal_information


    def clean_name(self, string):
        return string.strip().replace(':','').replace(' / ','_').replace(' ','_').replace('-','_').replace('/','_').lower()
    

    def get_address(self, address_node):
        address = ''

        if "unparsedStreet" in address_node.keys():
            address = f"{address_node['unparsedStreet']} {address_node['city']}, {address_node['stateCode']} {address_node['postalCode']}"
        else:
            address = f"{address_node['houseNumber']} {address_node['streetName']} {address_node['city']}, {address_node['stateCode']} {address_node['postalCode']}"

        address = " ".join(address.split())
        return address
    
    
    def format_date(self, date):
        if "-" not in date:
            return date
        
        year, month, day  = date.split('-')
        return f"{month}/{day}/{year}"