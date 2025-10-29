"""
Amazon FBA Profitability Calculator Agent
Automates clicking "Continue as guest" and entering ASIN/SKU
"""

import asyncio
import re
import os
from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeout


class AmazonFBAAgent:
    def __init__(self):
        self.base_url = "https://sellercentral.amazon.com/hz/fba/profitabilitycalculator/index?lang=en_US"
        
    def extract_asin_from_url(self, amazon_url: str) -> str:
        """
        Extract ASIN from Amazon product URL
        
        Examples:
        - https://www.amazon.com/dp/B08N5WRWNW/
        - https://www.amazon.com/product-name/dp/B08N5WRWNW/ref=...
        """
        # Pattern to match ASIN (10 alphanumeric characters)
        patterns = [
            r'/dp/([A-Z0-9]{10})',
            r'/gp/product/([A-Z0-9]{10})',
            r'/ASIN/([A-Z0-9]{10})',
            r'[?&]ASIN=([A-Z0-9]{10})',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, amazon_url)
            if match:
                return match.group(1)
        
        # If no pattern matches, check if the input is already an ASIN
        if re.match(r'^[A-Z0-9]{10}$', amazon_url.strip()):
            return amazon_url.strip()
            
        raise ValueError(f"Could not extract ASIN from URL: {amazon_url}")
    
    async def run(self, amazon_url_or_asin: str, headless: bool = False):
        """
        Main method to run the agent
        
        Args:
            amazon_url_or_asin: Amazon product URL or ASIN/SKU
            headless: Whether to run browser in headless mode
        """
        # Extract ASIN from URL or use directly if it's already an ASIN
        try:
            asin = self.extract_asin_from_url(amazon_url_or_asin)
            print(f"✓ Extracted ASIN: {asin}")
        except ValueError as e:
            print(f"✗ Error: {e}")
            return
        
        async with async_playwright() as p:
            # Launch browser
            print("🚀 Launching browser...")
            browser = await p.chromium.launch(
                headless=headless,
                channel="chrome"  # Uses your installed Chrome
            )
            context = await browser.new_context()
            page = await context.new_page()
            
            # Screenshot directory (current directory)
            screenshot_dir = os.getcwd()
            
            try:
                # Navigate to FBA calculator with longer timeout
                print(f"📍 Navigating to {self.base_url}")
                await page.goto(self.base_url, wait_until="domcontentloaded", timeout=60000)
                
                # Wait a moment for page to fully load
                print("⏳ Waiting for page to load...")
                await page.wait_for_timeout(3000)
                
                # Click "Continue as guest" button if it exists
                print("🔘 Checking for 'Continue as guest' button...")
                
                guest_button_selectors = [
                    'button:has-text("Continue as guest")',
                    'a:has-text("Continue as guest")',
                ]
                
                button_clicked = False
                for selector in guest_button_selectors:
                    try:
                        await page.wait_for_selector(selector, timeout=3000)
                        await page.click(selector)
                        print("✓ Clicked 'Continue as guest' button")
                        button_clicked = True
                        await page.wait_for_timeout(2000)
                        break
                    except PlaywrightTimeout:
                        continue
                
                if not button_clicked:
                    print("✓ No guest button found (page loaded directly)")
                
                # Wait for the search input to be available
                print("⏳ Waiting for search field...")
                await page.wait_for_timeout(2000)
                
                # Find and fill the search field
                print("🔍 Looking for search input field...")
                
                search_selectors = [
                    'input[placeholder*="Search for product on Amazon"]',
                    'input[placeholder*="Search for product"]',
                    'input[name*="search"]',
                    'input[type="search"]',
                    'input[type="text"]',
                ]
                
                input_filled = False
                for selector in search_selectors:
                    try:
                        input_field = page.locator(selector).first
                        await input_field.wait_for(timeout=5000)
                        
                        # Clear any existing value
                        await input_field.clear()
                        
                        # Type the ASIN slowly (more human-like)
                        await input_field.fill(asin)
                        print(f"✓ Entered ASIN '{asin}' in search field")
                        input_filled = True
                        
                        # Wait a moment before clicking search
                        await page.wait_for_timeout(1000)
                        
                        # Now click the Search button instead of pressing Enter
                        print("🔍 Looking for Search button...")
                        search_button_selectors = [
                            'button:has-text("Search")',
                            'button[type="submit"]',
                            'input[type="submit"]',
                            'button.search-button',
                        ]
                        
                        button_found = False
                        for btn_selector in search_button_selectors:
                            try:
                                search_button = page.locator(btn_selector).first
                                await search_button.wait_for(timeout=3000)
                                await search_button.click()
                                print("✓ Clicked Search button")
                                button_found = True
                                break
                            except PlaywrightTimeout:
                                continue
                        
                        if not button_found:
                            # Fallback to pressing Enter
                            print("⚠ Search button not found, pressing Enter instead")
                            await input_field.press("Enter")
                        
                        break
                    except PlaywrightTimeout:
                        continue
                
                if not input_filled:
                    print("✗ Error: Could not find search input field")
                    screenshot_path = os.path.join(screenshot_dir, "error_screenshot.png")
                    await page.screenshot(path=screenshot_path, full_page=True)
                    print(f"📸 Saved screenshot to: {screenshot_path}")
                else:
                    # Wait for results to load
                    print("⏳ Waiting for results to load...")
                    await page.wait_for_timeout(5000)
                    
                    # Check if we got an error message
                    error_present = await page.locator('text="Failed to get product match"').count() > 0
                    
                    if error_present:
                        print("⚠ Warning: Amazon says 'Failed to get product match'")
                        print("   This might mean:")
                        print("   - The ASIN doesn't exist in the selected marketplace")
                        print("   - The product is restricted")
                        print("   - There's a temporary issue with Amazon's system")
                        screenshot_path = os.path.join(screenshot_dir, "no_match_screenshot.png")
                    else:
                        print("✓ Product loaded successfully!")
                        screenshot_path = os.path.join(screenshot_dir, "success_screenshot.png")
                    
                    await page.screenshot(path=screenshot_path, full_page=True)
                    print(f"📸 Screenshot saved to: {screenshot_path}")
                    
                    # Keep browser open for a few seconds to see results
                    if not headless:
                        print("⏳ Keeping browser open for 15 seconds so you can see the results...")
                        await page.wait_for_timeout(15000)
                
            except Exception as e:
                print(f"✗ Error occurred: {str(e)}")
                try:
                    screenshot_path = os.path.join(screenshot_dir, "error_screenshot.png")
                    await page.screenshot(path=screenshot_path, full_page=True)
                    print(f"📸 Saved error screenshot to: {screenshot_path}")
                except Exception as screenshot_error:
                    print(f"Could not save screenshot: {screenshot_error}")
            
            finally:
                await browser.close()
                print("👋 Browser closed")


async def main():
    """Example usage"""
    agent = AmazonFBAAgent()
    
    # Example: Using an Amazon URL
    example_url = "https://www.amazon.com/SHIWAGIN-Overland-Slide-Out-Chopping-Overlanding/dp/B09XQ2MQGV/ref=sr_1_1_sspa?crid=29OMTZR5XXYWU&dib=eyJ2IjoiMSJ9.2uzOkoVEEue2ciCwWHbnnFAPurwjYeXlYVHdVBzIF3DmlV_KzqzFkZ3YMEIpkegTEdcMQFbm_-i2SlkZFBhpluoZSf8R0EW90vHpC5-mIRV5bzC9e-z0ncKWDDOTQ4RngRBetvF-uJOUQx0qZONJH8-VQn-SXz1bu0N81Ba4dqnWcmMDjDPmcm59MAhLXCBMUOFslHuuu_shlRYv4UBbe12wx8vEDi4yOnovUZIioRmRefuBsPPOdAsMzdV9COephMeUSH0e1GPNTIUnST6n6QRZG_t3xCBKu8ceLGHOVJM.YD-9PHPEJo5DQh_mvboJVc95n9r2F_qSsJDihThUBgo&dib_tag=se&keywords=camp%2Bkitchen&qid=1761768045&sprefix=camp%2Bkitch%2Caps%2C344&sr=8-1-spons&sp_csd=d2lkZ2V0TmFtZT1zcF9hdGY&th=1"
    
    # Or use just an ASIN
    # example_url = "B0DHKVPYDS"
    
    print("=" * 60)
    print("Amazon FBA Calculator Agent")
    print("=" * 60)
    
    # Run with headless=False to see the browser in action
    await agent.run(example_url, headless=False)


if __name__ == "__main__":
    # Run the agent
    asyncio.run(main())