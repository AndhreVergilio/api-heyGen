import sqlite3
import time
import json
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from hashlib import md5
from datetime import datetime
from selenium.webdriver import ChromeOptions
import subprocess
import os
import sys
import requests
import pathlib

python_file_path = pathlib.Path(__file__).parent.resolve()
data_folder_path = python_file_path / "data"
wav_folder_path = str(python_file_path) + "/data" + "/wav"
json_folder_path = str(python_file_path) + "/data" + "/json"

try:
    os.chdir(str(python_file_path) + "/data")
except FileNotFoundError:
    os.mkdir(str(python_file_path) + "/data")
    os.mkdir(str(python_file_path) + "/data" + "/wav")
    os.mkdir(str(python_file_path) + "/data" + "/json")
    os.chdir(str(python_file_path) + "/data")

create_table = """ CREATE TABLE IF NOT EXISTS records_api (
id TEXT PRIMARY KEY,
request_date TEXT NOT NULL,
script text NOT NULL,
status INTEGER NOT NULL); """

insert_into_records_api = """ INSERT INTO records_api (id, request_date, script, status)
VALUES (?, ?, ?, ?); """

update_records_api = """ UPDATE records_api set status = 1 where id = ?"""

with sqlite3.connect("DB.sqlite") as conn:
    cursor = conn.cursor()
    cursor.execute(create_table)
    conn.commit()

class InterfaceSelenium:

    def __init__(self, driver, login_page, username, password):
        self.driver = driver
        self.username = username
        self.password = password
        self.login_page = login_page
        self.logged_in = False
        self.active_tabs = []

    @staticmethod
    def return_error(tipo: enumerate[Exception]):
        if tipo == "Login":
            pass

    async def login (self):

        self.driver.get(self.login_page)
        self.driver.implicitly_wait(5)
        try:
            email_box = self.driver.find_element(By.ID, "email")
            login_email_box = WebDriverWait(self.driver, 50).until(EC.presence_of_element_located((By.ID, "email")))
            login_email_box.send_keys(self.username)

        finally:
            try:
                login_email = self.driver.find_element(By.XPATH, "//button[contains(., 'Continue')]")
                login_email_button = WebDriverWait(self.driver, 50).until(EC.element_to_be_clickable(login_email))
                self.driver.execute_script("arguments[0].click();", login_email_button)
                # login_email_button.click()

            finally:
                login_password_box = self.driver.find_element(By.ID, "password")
                login_password_box.send_keys(self.password)
                login_password_button = self.driver.find_element(By.XPATH, "//button[contains(., 'Log in')]")
                login_email_button = WebDriverWait(self.driver, 50).until(EC.element_to_be_clickable(login_password_button))
                login_email_button.click()
                self.logged_in = True
                self.active_tabs.append({"login": self.driver.current_window_handle})
                time.sleep(10)
                return {"logged_in": self.logged_in}

    def get_logged_in(self):
        return self.logged_in

    def get_active_tabs(self):
        return self.active_tabs

    def append_active_tab(self, tab):
        self.active_tabs.append(tab)

class RequestsSelenium(InterfaceSelenium):



     def __init__(self, login_page, username, password, request_page):
        self.download_folder = str(pathlib.Path(__file__).parent.resolve()) + "/data" + "/json"
        prefs = {
        "download.default_directory": self.download_folder,
        "download.directory_upgrade": True,
        "download.prompt_for_download": False,}
        chromeOptions = ChromeOptions()
        chromeOptions.add_argument("--headless")
        chromeOptions.add_argument("--ignore-certificate-errors")
        chromeOptions.add_argument("--allow-running-insecure-content")
        chromeOptions.add_argument("--window-size=1920x1080")
        chromeOptions.add_argument("--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/92.0.4515.159 Safari/537.36")
        chromeOptions.add_experimental_option("prefs", prefs)
        self.driver = webdriver.Chrome(options=chromeOptions)
        self.login_page = login_page
        self.username = username
        self.password = password
        self.request_page = request_page
        super().__init__(self.driver, self.login_page, self.username, self.password)
        if not super().get_logged_in():
            super().login()

     async def new_request(self):
         self.driver.switch_to.new_window('tab')
         self.driver.get(self.request_page)
         super().append_active_tab({"request": self.driver.current_window_handle})
         return self.driver.current_window_handle

     async def new_download(self, tab, script):
        try:
            print(self.get_logged_in())
            if self.get_logged_in():
                self.driver.switch_to.window(tab)
                script_reference_box = "//span[@data-node-view-content]/ancestor::div[@contenteditable='true']"
                WebDriverWait(self.driver, 20).until(EC.presence_of_element_located((By.XPATH, script_reference_box)))
                script_box = self.driver.find_element(By.XPATH, script_reference_box)
                self.driver.execute_script("arguments[0].focus();", script_box)
                self.driver.execute_script("window.last_download_name = null;")
                self.driver.execute_script("""
                            var editor = arguments[0];
                            var text = arguments[1];
        
                            editor.focus();
        
                            document.execCommand('insertText', false, text);
        
                            editor.dispatchEvent(new Event('input', { bubbles: true }));
                        """, script_box, script)

                self.driver.execute_script(""" (function() {
                
                    function downloadStringAsFile(content, filename) {
                        const blob = new Blob([content], { type: 'application/json' });
                        const url = URL.createObjectURL(blob);
                        const a = document.createElement('a');
                        a.href = url;
                        a.download = filename;
                        document.body.appendChild(a);
                        a.click();
                        document.body.removeChild(a);
                        URL.revokeObjectURL(url);
                        console.log(`Arquivo baixado: ${filename}`);
                    }
                
                    const originalFetch = window.fetch;
                    
                    window.fetch = async function(...args) {
                        const [resource, config] = args;
                        const url = typeof resource === 'string' ? resource : resource.url;
                
                        const response = await originalFetch.apply(this, args);
                
                        if (url && url.includes("text_to_speech.stream")) {
                            console.log("Request TTS detectado (Fetch):", url);
                
                
                            const responseClone = response.clone();
                
                            responseClone.text().then(textData => {
                
                                const timestamp = new Date().getTime();
                                const filename = `heygen_response_${timestamp}.json`;
                                
                                downloadStringAsFile(textData, filename);
                            }).catch(err => {
                                console.error("Erro ao ler stream do fetch:", err);
                            });
                        }
                
                        return response;
                    };
                
                
                    const originalOpen = XMLHttpRequest.prototype.open;
                
                    XMLHttpRequest.prototype.open = function(method, url) {
                        this.addEventListener('load', function() {
                            if (url && url.includes("text_to_speech.stream")) {
                
                                console.log("Request TTS detectado (XHR):", url);
                                
                                const responseData = this.responseText;
                                if (responseData) {
                                    const timestamp = new Date().getTime();
                                    const filename = `heygen_response_xhr_${timestamp}.json`;
                                    downloadStringAsFile(responseData, filename);
                                }
                            }
                        });
                        return originalOpen.apply(this, arguments);
                    };
                
                })(); """)

        finally:
            generate_button_class = "//button[.//iconpark-icon[@name='play-s']]"
            generate_button = self.driver.find_element(By.XPATH, generate_button_class)
            time.sleep(2)
            self.driver.execute_script("arguments[0].click();", generate_button)
            time.sleep(10)
            self.driver.close()

     def latest_file_in_folder(self, folder):
         if sys.platform.startswith("win"):
             command = f'dir "{folder}" /b /o-d /A-D'
         else:
             command = f'ls -tp "{folder}" | grep -v / | head -n 1'
         output = subprocess.check_output(command, shell=True, stderr=subprocess.STDOUT)
         decoded_output = output.decode(sys.getfilesystemencoding(), errors='ignore').strip()
         files = decoded_output.splitlines()
         latest_filename = files[0].strip()
         self.file = os.path.join(folder, latest_filename).replace('\\', '\\\\')

     def get_file(self):
         self.latest_file_in_folder(self.download_folder)
         return self.file

def read_json_stream(file_path):

 processed_data = []

 try:
     with open(file_path, 'r', encoding='utf-8') as file:

         for line in file:
             line = line.strip()
             if not line:
                 continue

             try:

                 json_object = json.loads(line)
                 processed_data.append(json_object)


                 if 'data' in json_object and 'audio_url' in json_object['data']:
                     print(f"URL Found: {json_object['data']['audio_url']}")

             except json.JSONDecodeError as e:
                 print(f"Error decoding line: {e}")

     return processed_data

 except FileNotFoundError:
     print(f"File not found: {file_path}")
     return []

app = FastAPI()

class Payload(BaseModel):
    email: str
    password: str
    script: str

class Download(BaseModel):
    id_request: str

@app.get("/item/")
async def read_item(request_id: str):
    cur = conn.cursor()
    cur.execute('SELECT * FROM records_api where id = ?', (request_id,))
    rows = cur.fetchall()
    list_hits = []
    for row in rows:
        list_hits.append({"id": row[0], "date": row[1], "script": row[2], "status": row[3]})
    json_list_hits = json.dumps(list_hits).encode("utf-8")
    return json_list_hits

@app.get("/items/")
async def read_item(item_status: int):
    with sqlite3.connect("DB.sqlite") as conn:
        cur = conn.cursor()
        cur.execute('SELECT * FROM records_api where status = ?', (item_status,))
        rows = cur.fetchall()
        list_hits = []
        for row in rows:
            list_hits.append({"id": row[0], "date": row[1], "script": row[2], "status": row[3]})
        json_list_hits = json.dumps(list_hits).encode("utf-8")
        return json_list_hits

@app.put("/request/")
async def update_item(item: Payload):
    new_interface = RequestsSelenium("https://app.heygen.com/login", item.email, item.password, "https://app.heygen.com/create-v4/draft?vt=p&fromCreateButton=true")
    await new_interface.login()
    page_id = await new_interface.new_request()
    await new_interface.new_download(page_id, item.script)
    request_id = md5(str(datetime.now()).encode()).hexdigest()
    with sqlite3.connect("DB.sqlite") as conn:
        cursor = conn.cursor()
        cursor.execute(insert_into_records_api, [request_id, datetime.today().strftime('%Y-%m-%d'), item.script, 0])
        conn.commit()
    audio_json = read_json_stream(new_interface.get_file())
    print(audio_json[-1]['audio_url'])
    url = audio_json[-1]['audio_url']
    save_path = f"{wav_folder_path}/{request_id}.wav"
    try:
        with requests.get(url, stream=True) as response:
            response.raise_for_status()
            with open(save_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
    except:
        raise HTTPException(status_code=404, detail="erro ao solicitar download")

    finally:
        with sqlite3.connect("DB.sqlite") as conn:
            cursor = conn.cursor()
            cursor.execute(update_records_api,[request_id,])
            conn.commit()


    return {"request_id": request_id}

@app.get("/download/")
async def download(request_id: str):
    abs_file = os.path.join(wav_folder_path, request_id + ".wav")
    print(f"Downloading {abs_file}")
    if not os.path.exists(abs_file):
        raise HTTPException(status_code=404, detail="Arquivo wav não encontrado")

    return FileResponse(
        path=abs_file,
        media_type="audio/wav",  # MIME type for WAV
        filename=os.path.basename(request_id + ".wav"))