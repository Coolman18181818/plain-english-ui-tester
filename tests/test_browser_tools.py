"""Integration tests for the Selenium tools, using real headless Chrome and the demo site."""
import pytest

from agent.browser_tools import BrowserTools
from agent.demo_server import start_demo_server


@pytest.fixture(scope="module")
def site():
    server, base_url = start_demo_server()
    yield base_url
    server.shutdown()


@pytest.fixture
def browser(site, tmp_path):
    tools = BrowserTools(allowed_url_prefix=site, screenshot_dir=tmp_path)
    yield tools
    tools.close()


def test_successful_login_shows_dashboard(browser, site):
    browser.run("open_url", {"url": site + "login.html"})
    browser.run("type_text", {"selector": "#username", "text": "student"})
    browser.run("type_text", {"selector": "#password", "text": "intern2026"})
    browser.run("click", {"selector": "#login-btn"})

    page, is_error = browser.run("read_page", {})
    assert not is_error
    assert "Welcome, student" in page
    assert "Applications submitted: 3" in page


def test_wrong_password_shows_error(browser, site):
    browser.run("open_url", {"url": site + "login.html"})
    browser.run("type_text", {"selector": "#username", "text": "student"})
    browser.run("type_text", {"selector": "#password", "text": "nope"})
    browser.run("click", {"selector": "#login-btn"})

    page, _ = browser.run("read_page", {})
    assert "Invalid username or password" in page


def test_read_page_lists_selectors(browser, site):
    browser.run("open_url", {"url": site + "login.html"})
    page, _ = browser.run("read_page", {})
    for selector in ("#username", "#password", "#login-btn"):
        assert selector in page


def test_guardrail_blocks_other_websites(browser):
    result, _ = browser.run("open_url", {"url": "https://example.com"})
    assert result.startswith("BLOCKED")


def test_missing_element_returns_error_instead_of_crashing(browser, site):
    browser.run("open_url", {"url": site + "login.html"})
    result, is_error = browser.run("click", {"selector": "#does-not-exist"})
    assert is_error
    assert "not found" in result


def test_planted_logout_bug_is_present(browser, site):
    """Test case 03 expects the agent to FAIL. Prove the bug is really there."""
    browser.run("open_url", {"url": site + "login.html"})
    browser.run("type_text", {"selector": "#username", "text": "student"})
    browser.run("type_text", {"selector": "#password", "text": "intern2026"})
    browser.run("click", {"selector": "#login-btn"})
    browser.run("click", {"selector": "#logout-btn"})

    page, _ = browser.run("read_page", {})
    assert "Intern Portal - Login" not in page  # did NOT return to the login page
    assert "404" in page


def test_screenshot_is_saved(browser, site, tmp_path):
    browser.run("open_url", {"url": site + "login.html"})
    browser.run("take_screenshot", {"name": "login page"})
    assert (tmp_path / "login_page.png").exists()
