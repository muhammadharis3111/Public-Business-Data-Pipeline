import time
import logging

import requests

log = logging.getLogger("collector")


class PoliteSession:

    def __init__(self, user_agent, delay=1.5, retries=2):
        self.s = requests.Session()
        self.s.headers["User-Agent"] = user_agent
        self.delay = delay
        self.retries = retries
        self._last = 0.0

    def _wait(self):
        current_time = time.monotonic()
        time_since_last = current_time - self._last
        gap = self.delay - time_since_last
        if gap > 0:
            time.sleep(gap)
        self._last = time.monotonic()

    def get(self, url, **kw):
        result = self._request("GET", url, **kw)
        return result

    def post(self, url, **kw):
        result = self._request("POST", url, **kw)
        return result

    def _request(self, method, url, **kw):
        if "timeout" not in kw:
            kw["timeout"] = 30
        
        attempt = 0
        while attempt <= self.retries:
            self._wait()
            
            try:
                r = self.s.request(method, url, **kw)
                
                if r.status_code == 429 or r.status_code >= 500:
                    raise requests.HTTPError(str(r.status_code) + " for " + url)
                
                return r
                
            except requests.RequestException as e:
                wait_time = self.delay * (attempt + 1) * 2
                log.warning("request failed (%s/%s): %s -> retry in %.1fs",
                            attempt + 1, self.retries + 1, e, wait_time)
                
                if attempt == self.retries:
                    log.error("giving up on %s", url)
                    return None
                
                time.sleep(wait_time)
            
            attempt = attempt + 1
        
        return None
