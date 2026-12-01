class RequestMoreThanAvailableException(Exception):
    def __init__(self, msg: str, r_c: int, a_c: int) -> None:
        super().__init__(msg)
        self.msg = msg
        self.r_c = r_c
        self.a_c = a_c
        self.args = (r_c, a_c)

    def __str__(self) -> str:
        return self.msg


class ApiException(Exception):
    def __init__(self, msg: str) -> None:
        super().__init__(msg)
        self.msg = msg

    def __str__(self) -> str:
        return self.msg
