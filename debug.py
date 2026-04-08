from seleniumbase import SB
with SB(uc=True, headless=False) as sb:
    sb.uc_open_with_reconnect("https://demo.turnstile.workers.dev/", 4)
    sb.uc_gui_click_captcha()
    sb.sleep(5)
    print(sb.get_page_source()[:2000])
