"""The tools the agent is allowed to use.

The LLM never touches the browser directly. It *asks* for a tool (e.g. click),
this file runs it with Selenium, and the text result is sent back to the LLM.
"""
import re
from pathlib import Path

from selenium import webdriver
from selenium.common.exceptions import TimeoutException, WebDriverException
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

MAX_PAGE_TEXT = 3000  # keep tool results short so we don't waste tokens


class BrowserTools:
    def __init__(self, allowed_url_prefix: str, screenshot_dir: Path,
                 headless: bool = True, timeout: int = 5):
        options = webdriver.ChromeOptions()
        if headless:
            options.add_argument("--headless=new")
        options.add_argument("--window-size=1280,800")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        self.driver = webdriver.Chrome(options=options)  # Selenium Manager finds the driver
        self.wait = WebDriverWait(self.driver, timeout)    # explicit waits, no time.sleep()
        self.allowed_url_prefix = allowed_url_prefix
        self.screenshot_dir = Path(screenshot_dir)
        self.screenshot_dir.mkdir(parents=True, exist_ok=True)

    # ---------- tools ----------

    def open_url(self, url: str) -> str:
        # Guardrail: the agent may only visit the site under test.
        if not url.startswith(self.allowed_url_prefix):
            return f"BLOCKED: only URLs starting with {self.allowed_url_prefix} are allowed."
        self.driver.get(url)
        return f"Opened {self.driver.current_url} (page title: {self.driver.title!r})"

    def type_text(self, selector: str, text: str) -> str:
        element = self.wait.until(EC.visibility_of_element_located((By.CSS_SELECTOR, selector)))
        element.clear()
        element.send_keys(text)
        return f"Typed {len(text)} characters into {selector}"

    def click(self, selector: str) -> str:
        element = self.wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, selector)))
        element.click()
        return f"Clicked {selector}. Current URL: {self.driver.current_url}"

    def read_page(self) -> str:
        """Return what a tester would see: URL, title, visible text and clickable/typeable elements."""
        body_text = self.driver.find_element(By.TAG_NAME, "body").text[:MAX_PAGE_TEXT]
        elements = []
        for el in self.driver.find_elements(By.CSS_SELECTOR, "input, button, a, select, textarea"):
            if not el.is_displayed():
                continue
            selector = self._selector_for(el)
            if selector:
                label = el.text.strip() or el.get_attribute("type") or ""
                elements.append(f"- {selector} ({el.tag_name} {label})".rstrip())
        return (
            f"URL: {self.driver.current_url}\n"
            f"Title: {self.driver.title}\n"
            f"Visible text:\n{body_text}\n\n"
            "Interactive elements (use these CSS selectors):\n" + ("\n".join(elements) or "- none")
        )

    def take_screenshot(self, name: str) -> str:
        safe_name = re.sub(r"[^a-zA-Z0-9_-]", "_", name)[:40] or "screenshot"
        path = self.screenshot_dir / f"{safe_name}.png"
        self.driver.save_screenshot(str(path))
        return f"Saved screenshot {path.name}"

    # ---------- helpers ----------

    @staticmethod
    def _selector_for(el):
        if el.get_attribute("id"):
            return f"#{el.get_attribute('id')}"
        if el.get_attribute("name"):
            return f'{el.tag_name}[name="{el.get_attribute("name")}"]'
        return None

    def run(self, tool_name: str, tool_input: dict):
        """Run one tool by name. Returns (result_text, is_error)."""
        handlers = {
            "open_url": self.open_url,
            "type_text": self.type_text,
            "click": self.click,
            "read_page": self.read_page,
            "take_screenshot": self.take_screenshot,
        }
        if tool_name not in handlers:
            return f"ERROR: unknown tool {tool_name!r}", True
        try:
            return handlers[tool_name](**tool_input), False
        except TimeoutException:
            return f"ERROR: element not found or not visible: {tool_input.get('selector')}", True
        except WebDriverException as e:
            first_line = (e.msg or str(e)).splitlines()[0]
            return f"ERROR: browser error: {first_line}", True

    def close(self):
        self.driver.quit()
