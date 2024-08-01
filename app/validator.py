from abc import ABC, abstractmethod
import json
from json import JSONDecodeError
from typing import Dict
from httpx import AsyncClient, Response
from parsel import Selector
from fastapi.logger import logger

from models import *


class Validator(ABC):
    """
    Abstract base class for user validation.

    This class provides a template for creating validators that authenticate users
    against different services.
    """

    DEFAULT_HEADERS = {
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en",
        "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/127.0.0.0 Safari/537.36"
    }

    def __init__(self, user: User) -> None:
        """
        Initialize the Validator with a user.
        """
        self.user = user
        self._validation_status = None

    @property
    def validation_status(self) -> bool:
        return self._validation_status if self._validation_status is not None else "unexpected error"

    @validation_status.setter
    def validation_status(self, value: str) -> None:
        self._validation_status = value

    async def _make_request(self, client: AsyncClient, url: str, method: str, json: Dict = None, data: Dict = None) -> Response:
        """
        Make an asynchronous HTTP request.
        """
        try:
            response = await client.request(
                url=url,
                method=method,
                json=json,
                data=data,
            )
        except Exception as ex:
            logger.debug(f"Error while making {method} request to {url}")
            logger.exception(ex)
            response = None
        else:
            return response
    
    def _json(self, response: Response) -> Dict:
        try:
            data = response.json()
            return data
        except JSONDecodeError:
            return {}
    
    def _selector(self, html: str) -> Selector:
        return Selector(html)
    
    @abstractmethod
    async def validate(self) -> None:
        """
        Abstract method to be implemented by subclasses for user validation.
        """
        pass


class IdentityIqValidator(Validator):
    """
    Validator class for authenticating users against the IdentityIQ service.
    """

    auth_url: str =  "https://member.identityiq.com/RedesignLogin.aspx/auth"

    async def validate(self):
        async with AsyncClient(headers=self.DEFAULT_HEADERS) as client:
            try:
                response = await self._make_request(
                    client=client, 
                    url=self.auth_url, 
                    method="POST", 
                    json={
                        "username": self.user.username,
                        "password": self.user.password
                    }
                )
                if response is None:
                    return
                if response.status_code == 403:
                    self.validation_status = "invalid"
                    return
                if response.status_code == 200:
                    json_data = self._json(response)
                    if not json_data:
                        self.validation_status = "invalid"
                        return
                    err = json.loads(json_data.get('d', '{}')).get("ErrorMessage")
                    if err:
                        self.validation_status = "invalid"
                    else:
                        self.validation_status = "valid"
            except Exception as ex:
                logger.debug("Error while validating identityiq")
                logger.error(ex)
                    

class PrivacyGuardValidator(Validator):
    """
    Validator class for authenticating users against the PrivacyGuard service.
    """
    
    login_url: str = "https://www.privacyguard.com/secure/Signin.aspx"

    async def validate(self):
        async with AsyncClient(headers=self.DEFAULT_HEADERS) as client:
            try:
                response = await self._make_request(client, self.login_url, "GET")
                if response is None:
                    return

                formdata = self.extract_formdata(response.text)
                formdata.update({"signin_username": self.user.username})
                auth_token = self.extract_auth_token(response.text)
                response = await self._make_request(client, self.login_url, "POST", data=formdata)
                if response is None:
                    return
                if self.is_invalid_information(response.text):
                    self.validation_status = "invalid"
                    return
                
                formdata = self.extract_formdata(response.text)
                formdata.update({"signin_password": self.user.password, "ssnLast4Digits": self.user.last_four_digits, "authToken": auth_token})
                response = await self._make_request(client, self.login_url, "POST", data=formdata)
                if response is None:
                    return
                if self.is_invalid_information(response.text):
                    self.validation_status = "invalid"
                    return
                if self.is_account_locked(response.text):
                    self.validation_status = "invalid"
                    return
                if response.status_code == 302:
                    self.validation_status = "valid"
            except Exception as ex:
                logger.debug("Error while validating privacyguard")
                logger.error(ex)
    
    def extract_formdata(self, html: str) -> Dict:
        selector = self._selector(html)
        formdata = {}
        for inp in selector.xpath("//form//input"):
            inp_name = inp.xpath("./@name").get('')
            if not inp_name:
                continue
            inp_value = inp.xpath("./@value").get()
            formdata[inp_name] = inp_value
        return formdata

    def extract_auth_token(self, html: str) -> str:
        selector = self._selector(html)
        script = selector.xpath("//script[@type='text/javascript' and contains(text(), 'doTokenCheck')]").get()
        start_index = script.find("hf.sa('value','") + len("hf.sa('value','")
        end_index = script.find("'", start_index)
        auth_token = script[start_index:end_index]
        return auth_token

    def is_account_locked(self, html: str) -> bool:
        selector = self._selector(html)
        return bool(selector.xpath("//span[@class='validateError' and contains(text(), 'locked')]"))
    
    def is_invalid_information(self, html: str) -> bool:
        selector = self._selector(html)
        invalid_username_flag = selector.xpath("//span[@class='validateError' and contains(text(), 'enter valid Username')]")
        invalid_password_flag = selector.xpath("//span[@class='validateError' and contains(text(), 'Password must be')]")
        invalid_password_or_digits_flag = selector.xpath("//span[@class='validateError' and contains(text(), 'information is incorrect')]")
        return bool(invalid_username_flag or invalid_password_flag or invalid_password_or_digits_flag)
    

class SmartCreditValidator(Validator):
    """
    Validator class for authenticating users against the SmartCredit service.
    """
    
    login_url: str = "https://www.smartcredit.com/login/" 

    async def validate(self) -> None:
        async with AsyncClient(headers=self.DEFAULT_HEADERS) as client:
            try:
                response = await self._make_request(client, self.login_url, "GET")  # /login/, not /login
                if response is None:
                    return
                formdata = self.extract_formdata(response.text)
                
                # /login, not /login/
                response = await self._make_request(client, self.login_url.rstrip("/"), "POST", data=formdata)
                if response is None:
                    return
                status_code, location = response.status_code, response.headers.get("location",'')
                if status_code == 302 and '/member/home' in location:
                    self.validation_status = "valid"
                elif status_code == 302 and 'invalid-login' in location:
                    self.validation_status = "invalid"
            except Exception as ex:
                logger.debug("Error while validating smartcredit")
                logger.error(ex)

    def extract_formdata(self, html: str) -> Dict:
        selector = self._selector(html)
        formdata = {}
        for inp in selector.xpath("//form//input"):
            inp_name = inp.xpath("./@name").get('')
            if 'rememberme' in inp_name.lower():
                continue
            inp_value = inp.xpath("./@value").get()
            formdata[inp_name] = inp_value
        formdata.update({
            "j_username": self.user.username,
            "j_password": self.user.password,
            "loginbttn": ''
        })
        return formdata    