import webview
import os
import sys
import subprocess
import threading
import time
import json
import keyboard
import ctypes
import requests
import webbrowser
from datetime import datetime

def resource_path(relative_path):
    """ Определение пути к ресурсам для PyInstaller """
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

class Api:
    def __init__(self):
        self._window = None
        self._overlay_window = None
        self.vision_process = None
        
        # Объекты DLL
        self.clicker_dll = None
        self.jump_dll = None
        self.recoil_dll = None
        
        self.is_db_active = False
        self.current_db_bind = 'z'
        self.logging_enabled = True
        self.logs = []
        
        # Состояния для оверлея
        self.features_state = {
            "Deathball Bot": False,
            "Auto Clicker": False,
            "Evade Bhop": False,
            "CS2 Bhop": False,
            "CS2 Recoil": False
        }

        # Предварительная зачистка при старте
        self.force_kill_process("vision_bot.exe")

        # Запуск фонового слушателя клавиш (daemon=True для выхода вместе с main)
        threading.Thread(target=self.global_hotkey_listener, daemon=True).start()

    def set_window(self, window):
        self._window = window

    # --- СИСТЕМА И ЗАКРЫТИЕ ---
    def cleanup_and_exit(self):
        """ Принудительное завершение всех процессов при закрытии """
        print("Cleaning up...")
        try:
            # Убиваем дочерние EXE
            self.force_kill_process("vision_bot.exe")
            
            # Останавливаем DLL функции (если предусмотрено в DLL)
            if self.clicker_dll: self.clicker_dll.Stop()
            if self.jump_dll: self.jump_dll.Stop()
            if self.recoil_dll: self.recoil_dll.StopRecoil()
            
            # Самоубийство процесса main.exe и всего дерева
            current_pid = os.getpid()
            subprocess.Popen(f"taskkill /F /PID {current_pid} /T", shell=True, creationflags=subprocess.CREATE_NO_WINDOW)
        except:
            os._exit(0)

    def close_window(self):
        self.cleanup_and_exit()

    def force_kill_process(self, name):
        try:
            subprocess.run(["taskkill", "/F", "/IM", name, "/T"], 
                           capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
        except: pass

    # --- ОВЕРЛЕЙ (HUD) ---
    def launch_overlay(self):
        if self._overlay_window: return
        try:
            self._overlay_window = webview.create_window(
                "MistyOverlay", resource_path("overlay.html"),
                width=220, height=260, x=30, y=30,
                frameless=True, on_top=True, transparent=True, easy_drag=True
            )
            # Задержка перед первой отправкой данных, чтобы JS успел загрузиться
            threading.Timer(2.5, self.push_overlay_update).start()
        except: pass

    def toggle_overlay_window(self, state):
        if state: self.launch_overlay()
        else:
            if self._overlay_window:
                self._overlay_window.destroy()
                self._overlay_window = None

    def push_overlay_update(self):
        if self._overlay_window:
            try:
                data = json.dumps(self.features_state)
                self._overlay_window.evaluate_js(f"if(window.updateState) updateState({data})")
            except: pass

    def update_feature_state(self, name, is_active):
        if name in self.features_state:
            self.features_state[name] = is_active
            self.push_overlay_update()

    # --- DEATHBALL БОТ (EXE) ---
    def global_hotkey_listener(self):
        while True:
            if self.current_db_bind and self.current_db_bind.lower() != 'none':
                try:
                    if keyboard.is_pressed(self.current_db_bind):
                        self.toggle_deathball_logic()
                        while keyboard.is_pressed(self.current_db_bind):
                            time.sleep(0.1)
                except: pass
            time.sleep(0.01)

    def toggle_deathball_logic(self):
        if not self.is_db_active:
            self.launch_vision_bot()
        else:
            self.stop_vision_bot()
        
        if self._window:
            self._window.evaluate_js(f"if(document.getElementById('db-toggle')) document.getElementById('db-toggle').checked = {json.dumps(self.is_db_active)}")
        self.update_feature_state("Deathball Bot", self.is_db_active)

    def launch_vision_bot(self):
        self.force_kill_process("vision_bot.exe")
        path = resource_path("vision_bot.exe")
        if os.path.exists(path):
            self.vision_process = subprocess.Popen([path], creationflags=subprocess.CREATE_NO_WINDOW)
            self.is_db_active = True
            self.add_log("Roblox", "Vision Bot: ON")

    def stop_vision_bot(self):
        self.force_kill_process("vision_bot.exe")
        self.is_db_active = False
        self.add_log("Roblox", "Vision Bot: OFF")

    # --- ИНСТРУМЕНТЫ (DLL) ---
    def launch_clicker(self, cps, key_code_str):
        path = resource_path("clicker.dll")
        if not os.path.exists(path): return
        try:
            if not self.clicker_dll:
                self.clicker_dll = ctypes.WinDLL(os.path.abspath(path))
            self.clicker_dll.Start(int(cps), int(key_code_str, 16))
            self.update_feature_state("Auto Clicker", True)
            self.add_log("Roblox", "Auto Clicker: ON")
        except: pass

    def stop_clicker(self):
        if self.clicker_dll: self.clicker_dll.Stop()
        self.update_feature_state("Auto Clicker", False)

    def launch_recoil(self, strength):
        path = resource_path("recoil.dll")
        if not os.path.exists(path): return
        try:
            if not self.recoil_dll:
                self.recoil_dll = ctypes.WinDLL(os.path.abspath(path))
            self.recoil_dll.StartRecoil(ctypes.c_float(float(strength)))
            self.update_feature_state("CS2 Recoil", True)
            self.add_log("CS2", "Recoil: ON")
        except: pass

    def stop_recoil(self):
        if self.recoil_dll: self.recoil_dll.StopRecoil()
        self.update_feature_state("CS2 Recoil", False)

    def launch_jump(self, key_code_str, category):
        path = resource_path("jump.dll")
        if not os.path.exists(path): return
        try:
            if not self.jump_dll:
                self.jump_dll = ctypes.WinDLL(os.path.abspath(path))
            # 25 мс — стандартная задержка для прыжка
            self.jump_dll.Start(25, int(key_code_str, 16))
            name = "Evade Bhop" if category == "Roblox" else "CS2 Bhop"
            self.update_feature_state(name, True)
            self.add_log(category, "Bhop: ON")
        except: pass

    def stop_jump(self):
        if self.jump_dll: self.jump_dll.Stop()
        self.update_feature_state("Evade Bhop", False)
        self.update_feature_state("CS2 Bhop", False)

    # --- ВСПОМОГАТЕЛЬНЫЕ ---
    def add_log(self, category, action):
        if not self.logging_enabled: return
        now = datetime.now().strftime("%H:%M:%S")
        self.logs.append({"time": now, "category": category, "action": action, "status": "OK"})

    def get_logs(self): return self.logs
    def set_logging_state(self, state): self.logging_enabled = state
    def set_db_bind_py(self, key): self.current_db_bind = key.lower()
    def minimize_window(self): self._window.minimize()
    def toggle_fullscreen(self): self._window.toggle_fullscreen()
    def launch_roblox(self): webbrowser.open("https://www.roblox.com/home")

    def init_launcher(self): 
        self.launch_overlay()
        return {"profile": {"success": False}}

if __name__ == '__main__':
    api = Api()
    window = webview.create_window(
        "Misty Launcher", resource_path("index.html"), 
        width=1150, height=750, frameless=True, js_api=api, background_color='#000000'
    )
    api.set_window(window)
    
    # Регистрация события жесткого закрытия
    window.events.closed += api.cleanup_and_exit
    
    webview.start()