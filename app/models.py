from pydantic import BaseModel
from typing import Optional


###################

class User(BaseModel):
    user_id: str
    username: str = None
    password: str = None
    last_four_digits: str = None

class IdentityIqUser(User):
    member_token: str = ""
    order_new_report: str = ""

class PrivacyGuardUser(User):
    pass

class SmartCreditUser(User):
    pass
