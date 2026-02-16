import cv2
import numpy as np
import mss
import pydirectinput
import time

# --- НАСТРОЙКИ (Оставлены без изменений) ---
MONITOR = {"top": 350, "left": 750, "width": 400, "height": 400}
LOWER_RED1 = np.array([0, 180, 200])
UPPER_RED1 = np.array([10, 255, 255])
LOWER_RED2 = np.array([170, 180, 200])
UPPER_RED2 = np.array([180, 255, 255])
STRIKE_AREA = 3000 

pydirectinput.PAUSE = 0
pydirectinput.FAILSAFE = False
# Включение оптимизаций процессора OpenCV
cv2.setUseOptimized(True)

def start_bot():
    # Инициализация mss один раз
    sct = mss.mss()
    
    # Кэширование методов и констант для скорости (Local Lookup)
    grab = sct.grab
    cvt = cv2.cvtColor
    in_range = cv2.inRange
    bit_or = cv2.bitwise_or
    morph = cv2.morphologyEx
    find_cnt = cv2.findContours
    cnt_area = cv2.contourArea
    arc_len = cv2.arcLength
    press = pydirectinput.press
    
    # Numpy функции
    np_frombuffer = np.frombuffer
    uint8 = np.uint8
    
    # Константы OpenCV
    # Используем BGRA2HSV, чтобы не тратить время на срез [:3]
    COLOR_BGRA2HSV = cv2.COLOR_BGRA2HSV 
    MORPH_OPEN = cv2.MORPH_OPEN
    RETR_EXT = cv2.RETR_EXTERNAL
    CHAIN_SIMPLE = cv2.CHAIN_APPROX_SIMPLE
    
    kernel = np.ones((3,3), uint8)
    four_pi = 12.56637

    while True:
        # Самый быстрый способ захвата в numpy array
        sct_img = grab(MONITOR)
        img = np_frombuffer(sct_img.raw, dtype=uint8).reshape((sct_img.height, sct_img.width, 4))
        
        # Конвертация сразу из BGRA в HSV (экономит операцию среза)
        hsv = cvt(img, COLOR_BGRA2HSV)

        # Создание маски
        mask = bit_or(in_range(hsv, LOWER_RED1, UPPER_RED1), 
                      in_range(hsv, LOWER_RED2, UPPER_RED2))
        
        mask = morph(mask, MORPH_OPEN, kernel)

        contours, _ = find_cnt(mask, RETR_EXT, CHAIN_SIMPLE)

        for cnt in contours:
            area = cnt_area(cnt)
            
            if area > 500: # Первичный фильтр шума
                perimeter = arc_len(cnt, True)
                if perimeter == 0: continue

                circularity = (four_pi * area) / (perimeter * perimeter)
                
                if circularity > 0.6 and area > STRIKE_AREA:
                    press('f')
                    # Убран print для скорости
                    # Небольшая задержка, чтобы не нажать F дважды за один кадр анимации
                    time.sleep(0.1) 
                    break 

if __name__ == "__main__":
    start_bot()