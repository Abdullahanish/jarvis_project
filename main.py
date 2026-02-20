# jarvis_assistant.py
import os
import time
import webbrowser
import getpass
import speech_recognition as sr
import pyttsx3
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import NoSuchElementException, TimeoutException
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from tkinter import Tk, filedialog

# ---------------------------
# Text-to-speech setup
# ---------------------------
engine = pyttsx3.init()
engine.setProperty("rate", 170)
engine.setProperty("volume", 1.0)

def speak(text):
    print("Jarvis:", text)
    engine.say(text)
    engine.runAndWait()

# ---------------------------
# Speech recognition
# ---------------------------
recognizer = sr.Recognizer()

def listen(timeout=5, phrase_time_limit=6):
    """Listen once and return lowercase recognized text or empty string on failure."""
    with sr.Microphone() as source:
        print("Listening...")
        recognizer.adjust_for_ambient_noise(source, duration=0.6)
        try:
            audio = recognizer.listen(source, timeout=timeout, phrase_time_limit=phrase_time_limit)
        except sr.WaitTimeoutError:
            return ""
    try:
        text = recognizer.recognize_google(audio)
        speak(text)
        return text.lower()
    except sr.UnknownValueError:
        return ""
    except sr.RequestError:
        speak("I couldn't reach the Google speech service. Check your internet.")
        return ""

# ---------------------------
# Selenium browser setup
# ---------------------------
def create_driver(download_dir=None, headless=False):
    chrome_options = Options()
    if headless:
        chrome_options.add_argument("--headless=new")
        chrome_options.add_argument("--disable-gpu")
    chrome_options.add_argument("--start-maximized")
    # optional: set download directory for Selenium-controlled browser
    if download_dir:
        prefs = {"download.default_directory": download_dir,
                 "download.prompt_for_download": False,
                 "safebrowsing.enabled": True}
        chrome_options.add_experimental_option("prefs", prefs)
    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=chrome_options)
    return driver

# Keep a global driver instance to reuse browser between commands
driver = None

def ensure_driver():
    global driver
    if driver is None:
        driver = create_driver()
    return driver

# ---------------------------
# Website helpers
# ---------------------------
COMMON_SITES = {
    "google": "https://www.google.com",
    "youtube": "https://www.youtube.com",
    "facebook": "https://www.facebook.com",
    "linkedin": "https://www.linkedin.com",
    "twitter": "https://twitter.com",
    "instagram": "https://www.instagram.com",
    "github": "https://www.github.com"
}

def open_website(site_name):
    url = COMMON_SITES.get(site_name, None)
    if not url:
        speak(f"I don't have {site_name} in my list.")
        return
    speak(f"Opening {site_name}")
    webdriver = ensure_driver()
    webdriver.get(url)

# ---------------------------
# Google search (type & search)
# ---------------------------
def google_search_and_type(query):
    speak(f"Searching Google for: {query}")
    driver = ensure_driver()
    driver.get("https://www.google.com")
    try:
        # accept cookies or dialog might block; attempt common buttons
        time.sleep(1)
        search_box = WebDriverWait(driver, 7).until(
            EC.presence_of_element_located((By.NAME, "q"))
        )
        search_box.clear()
        search_box.send_keys(query)
        search_box.send_keys(Keys.RETURN)
        time.sleep(1.5)
    except Exception as e:
        speak("Could not perform Google search because of a page issue.")
        print("google_search error:", e)

# ---------------------------
# Try to download first downloadable link from results (best-effort)
# ---------------------------
def google_search_and_download(query):
    speak(f"I will search Google for {query} and try to download the first file link found.")
    driver = ensure_driver()
    driver.get("https://www.google.com")
    try:
        box = WebDriverWait(driver, 7).until(EC.presence_of_element_located((By.NAME, "q")))
        box.send_keys(query + Keys.RETURN)
        # wait search results
        WebDriverWait(driver, 7).until(EC.presence_of_element_located((By.ID, "search")))
        links = driver.find_elements(By.CSS_SELECTOR, "a")
        # Heuristic: pick first anchor whose href looks like a file or directly downloadable (pdf, zip, exe, jpg, png)
        for a in links:
            href = a.get_attribute("href") or ""
            if any(href.lower().endswith(ext) for ext in [".pdf", ".zip", ".exe", ".jpg", ".jpeg", ".png", ".mp3", ".mp4"]):
                speak("Found a downloadable link, starting download.")
                a.click()
                return
        # fallback: click first result link
        first = driver.find_element(By.CSS_SELECTOR, "#search a")
        first.click()
        speak("Opened first search result — check the page to download manually.")
    except Exception as e:
        speak("I couldn't find a downloadable result automatically.")
        print("download error:", e)

# ---------------------------
# Open local file (select with file dialog)
# ---------------------------
def open_local_file():
    speak("Please choose a file from the dialog.")
    root = Tk()
    root.withdraw()
    file_path = filedialog.askopenfilename()
    root.destroy()
    if not file_path:
        speak("No file selected.")
        return
    speak(f"Opening file: {file_path}")
    try:
        os.startfile(file_path)     # Windows
    except AttributeError:
        # macOS / Linux fallback
        opener = "open" if os.name == "posix" and os.uname().sysname == "Darwin" else "xdg-open"
        os.system(f'{opener} "{file_path}"')

# ---------------------------
# Instagram automation (experimental)
# ---------------------------
def ig_get_credentials():
    user = os.getenv("IG_USER")
    pwd = os.getenv("IG_PASS")
    if not user:
        speak("Please say your Instagram username or type it in console.")
        # ask via input to avoid pasting passwords in chat
        user = input("Instagram username: ").strip()
    if not pwd:
        speak("I will prompt you to type your Instagram password privately (it will not be stored).")
        pwd = getpass.getpass("Instagram password (input is hidden): ")
    return user, pwd

def ig_login():
    """Log into Instagram using env vars or prompt. Returns True if success."""
    username, password = ig_get_credentials()
    driver = ensure_driver()
    driver.get("https://www.instagram.com/accounts/login/")
    try:
        # wait for login fields
        WebDriverWait(driver, 10).until(EC.presence_of_element_located((By.NAME, "username")))
        user_el = driver.find_element(By.NAME, "username")
        pass_el = driver.find_element(By.NAME, "password")
        user_el.clear()
        user_el.send_keys(username)
        pass_el.clear()
        pass_el.send_keys(password)
        pass_el.send_keys(Keys.RETURN)
        # handle post-login dialogs
        time.sleep(4)
        # sometimes Instagram asks to save info / notifications - try to close
        try:
            notnow = WebDriverWait(driver, 7).until(
                EC.element_to_be_clickable((By.XPATH, "//button[contains(text(),'Not Now') or contains(text(),'Not now')]"))
            )
            notnow.click()
        except Exception:
            pass
        speak("Logged into Instagram (or the login attempt completed).")
        return True
    except Exception as e:
        speak("Instagram login failed. Check your credentials or try again.")
        print("ig_login error:", e)
        return False

def ig_open_profile(username):
    driver = ensure_driver()
    driver.get(f"https://www.instagram.com/{username}/")
    speak(f"Opened Instagram profile {username}")

def ig_follow(username):
    driver = ensure_driver()
    driver.get(f"https://www.instagram.com/{username}/")
    time.sleep(2)
    try:
        # Follow button text might vary: 'Follow' or 'Message' when already following
        btn = WebDriverWait(driver, 7).until(EC.element_to_be_clickable((By.XPATH, "//button[.//span[text()='Follow'] or text()='Follow']")))
        btn.click()
        speak(f"Followed {username}")
    except Exception as e:
        speak("Could not follow — maybe you're already following or layout differs.")
        print("ig_follow error:", e)

def ig_comment_latest_post(username, message):
    driver = ensure_driver()
    driver.get(f"https://www.instagram.com/{username}/")
    time.sleep(2)
    try:
        # open first post
        first = WebDriverWait(driver, 7).until(EC.presence_of_element_located((By.CSS_SELECTOR, "article a")))
        first.click()
        time.sleep(2)
        comment_area = WebDriverWait(driver, 7).until(EC.presence_of_element_located((By.CSS_SELECTOR, "textarea[aria-label='Add a comment…'], textarea[aria-label='Add a comment']")))
        comment_area.click()
        comment_area.send_keys(message)
        comment_area.send_keys(Keys.RETURN)
        speak("Comment posted (if allowed).")
    except Exception as e:
        speak("Failed to post comment. Instagram layout may have changed or comments disabled.")
        print("ig_comment error:", e)

def ig_create_post_from_file():
    # Let user pick file
    root = Tk(); root.withdraw()
    speak("Please select an image or video file to post.")
    file_path = filedialog.askopenfilename(filetypes=[("Media files", "*.jpg *.jpeg *.png *.mp4")])
    root.destroy()
    if not file_path:
        speak("No file selected.")
        return
    speak("Uploading selected file to Instagram (experimental). Please watch the browser.")
    driver = ensure_driver()
    driver.get("https://www.instagram.com")
    time.sleep(2)
    # Instagram new post button: click the plus icon. We'll try to locate upload input directly.
    try:
        # Instagram file input sometimes hidden; we search for input[type='file']
        input_el = driver.find_element(By.CSS_SELECTOR, "input[type='file']")
        # Selenium file upload:
        input_el.send_keys(file_path)
        time.sleep(2)
        # Click next, caption, share flow (selectors change often)
        next_btn = WebDriverWait(driver, 7).until(EC.element_to_be_clickable((By.XPATH, "//button[contains(text(),'Next')] | //button[.='Next']")))
        next_btn.click()
        time.sleep(1)
        # add caption
        caption_area = WebDriverWait(driver, 7).until(EC.presence_of_element_located((By.TAG_NAME, "textarea")))
        caption = "Posted via Jarvis assistant"
        caption_area.send_keys(caption)
        share_btn = WebDriverWait(driver, 7).until(EC.element_to_be_clickable((By.XPATH, "//button[contains(text(),'Share')] | //button[.='Share']")))
        share_btn.click()
        speak("Post flow triggered. If selectors matched, the post should be published.")
    except Exception as e:
        speak("Could not complete post upload automatically — Instagram's web UI may have changed.")
        print("ig_create_post error:", e)

# ---------------------------
# Main assistant loop and command parsing
# ---------------------------
def parse_and_execute(command):
    command = command.lower()
    if "open" in command:
        # open website or local file
        for site in COMMON_SITES:
            if site in command:
                open_website(site)
                return
        if "file" in command or "open file" in command:
            open_local_file()
            return
        speak("Which site would you like me to open?")
    elif "search google for" in command or command.startswith("search"):
        # user might say: "jarvis search python tutorials" or "jarvis search google for python"
        if "search google for" in command:
            q = command.split("search google for",1)[1].strip()
        elif command.startswith("search "):
            q = command.split("search ",1)[1].strip()
        else:
            q = command.replace("search", "").strip()
        if q:
            google_search_and_type(q)
        else:
            speak("What should I search for?")
    elif "download" in command and "google" in command:
        # "download resume from google" : try best-effort
        # extract query after 'download' or 'from google'
        parts = command.replace("download", "").replace("from google", "").strip()
        query = parts or "download"
        google_search_and_download(query)
    elif "instagram" in command:
        # instagram actions
        if "login" in command or "log in" in command:
            ig_login()
        elif "open profile" in command:
            # expects username after 'profile' e.g., "open profile of username"
            tokens = command.split()
            # naive extraction
            if "of" in tokens:
                idx = tokens.index("of") + 1
                if idx < len(tokens):
                    username = tokens[idx]
                    ig_open_profile(username)
                    return
            speak("Tell me the Instagram username to open (type it now).")
            u = input("Instagram username: ").strip()
            ig_open_profile(u)
        elif "follow" in command:
            # expects 'follow username'
            parts = command.split()
            for i, w in enumerate(parts):
                if w == "follow" and i+1 < len(parts):
                    ig_follow(parts[i+1])
                    return
            speak("Which username should I follow? Type it below.")
            ig_follow(input("username: ").strip())
        elif "comment" in command:
            # expects 'comment username message' or 'comment on username'
            # simplified flow: ask the message then post comment on given username's latest post
            speak("Which profile would you like to comment on? Type the username.")
            uname = input("Instagram username: ").strip()
            speak("What should the comment say?")
            comment = input("Comment text: ").strip()
            ig_comment_latest_post(uname, comment)
        elif "post" in command or "upload" in command:
            # create post flow
            ig_create_post_from_file()
        else:
            speak("Instagram action not recognized. I can log in, open profile, follow, comment, or post files.")
    elif "time" in command:
        speak(time.strftime("The time is %I:%M %p"))
    elif "how are you" in command:
        speak("I'm fine, ready to help you.")
    elif "exit" in command or "quit" in command or "stop" in command:
        speak("Shutting down. Goodbye!")
        if driver:
            try:
                driver.quit()
            except:
                pass
        exit(0)
    else:
        speak("I didn't understand that command. Try: open google, search, instagram login, download, open file, post to instagram, or exit.")

# ---------------------------
# Main activation loop
# ---------------------------
def main_loop():
    speak("Jarvis ready. Say 'Jarvis' to activate me.")
    while True:
        text = listen(timeout=6, phrase_time_limit=4)
        if "jarvis" in text:
            speak("Yes? What can I do for you?")
            # Listen for the actual command
            cmd = listen(timeout=6, phrase_time_limit=8)
            if cmd:
                print("Command:", cmd)
                parse_and_execute(cmd)
            else:
                speak("I didn't catch that command.")
        # small delay to avoid spamming microphone
        time.sleep(0.6)

if __name__ == "__main__":
    try:
        main_loop()
    except KeyboardInterrupt:
        speak("Stopped by user. Bye.")
    finally:
        if driver:
            try:
                driver.quit()
            except:
                pass
