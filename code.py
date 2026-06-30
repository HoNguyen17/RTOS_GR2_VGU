from yolo_uno import *
from pins import *
from dht20 import *
from lcd1602 import *

import asyncio

# ---------------------------------------------------------------------
# Custom Semaphore (this platform's asyncio has no built-in Semaphore,
# same pattern used and verified in final_assignment.py)
# ---------------------------------------------------------------------
class Semaphore:
  def __init__(self, value=1):
    if value < 0:
      raise ValueError("ValueError")
    self.value = value
    self.waiting = []  # List of tokens

  async def acquire(self):
    if self.value > 0:
      self.value -= 1
      return True

    curr_task = asyncio.current_task() if hasattr(asyncio, 'current_task') else None
    self.waiting.append(curr_task)

    while self.value <= 0:
      await asleep_ms(10)  # Wait until a token is released
      if curr_task not in self.waiting:
        break

    self.value -= 1
    return True

  def release(self):
    self.value += 1
    if self.waiting:
      self.waiting.pop(0)
# =====================================================================

cooler_sem = Semaphore(0)
heater_sem = Semaphore(0)
humidifier_sem = Semaphore(0)

led_D13 = Pins(D13_PIN)

rgb_led_D3 = RGBLed(D3_PIN, 4)   # Heater actuator LED       (Port: D3.D4)
rgb_led_D5 = RGBLed(D5_PIN, 4)   # Cooler actuator LED       (Port: D5.D6)
rgb_led_D7 = RGBLed(D7_PIN, 4)   # Humidifier actuator LED   (Port: D7.D8)

dht20 = DHT20()      # Port: I2C1
lcd1602 = LCD1602()  # Port: I2C2

temp = 0
humi = 0

# Task 1: onboard heartbeat LED, blinks every 1 second
async def task_led_blinky():
  while True:
    await asleep_ms(1000)
    led_D13.toggle()

# Task 2: read temperature/humidity every 5 seconds, update LCD + Serial,
# then wake the heater/cooler/humidifier tasks
async def temp_and_humid():
  global temp, humi
  while True:
    temp = await dht20.atemperature()
    humi = await dht20.ahumidity()

    lcd1602.clear()
    lcd1602.show('TEMP: ', 0, 0)
    lcd1602.show(str(temp), 0, 9)
    lcd1602.show('HUMI: ', 1, 0)
    lcd1602.show(str(humi), 1, 9)
    print(temp, humi)

    heater_sem.release()
    cooler_sem.release()
    humidifier_sem.release()

    await asleep_ms(5000)

# Task 3: heater status indicator (3 fixed thresholds -> GREEN/ORANGE/RED)
HEATER_SAFE_MAX = 28      # temp < 28        -> SAFE
HEATER_WARNING_MAX = 35   # 28 <= temp < 35  -> WARNING

async def heater():
  while True:
    await heater_sem.acquire()
    if temp < HEATER_SAFE_MAX:
      print("SAFE")
      rgb_led_D3.show(0, hex_to_rgb('#00FF00'))   # Heater LED GREEN
    elif temp < HEATER_WARNING_MAX:
      print("WARNING")
      rgb_led_D3.show(0, hex_to_rgb('#FFA500'))   # Heater LED ORANGE
    else:
      print("DANGER")
      rgb_led_D3.show(0, hex_to_rgb('#FF0000'))   # Heater LED RED

# Task 4: cooler control, activates for a fixed duration once over threshold
COOLER_THRESHOLD = 37

async def cooler():
  while True:
    await cooler_sem.acquire()
    if temp > COOLER_THRESHOLD:
      print("Cooler ON")
      rgb_led_D5.show(0, hex_to_rgb('#00FF00'))
      await asleep_ms(5000)
      print("Cooler OFF")
      rgb_led_D5.show(0, hex_to_rgb('#000000'))
    else:
      rgb_led_D5.show(0, hex_to_rgb('#000000'))

# Task 5: humidifier control, GREEN(5s) -> YELLOW(3s) -> RED(2s), then re-check
HUMIDITY_THRESHOLD = 60

async def humidifier():
  while True:
    await humidifier_sem.acquire()
    if humi < HUMIDITY_THRESHOLD:
      print("Humidifier: GREEN")
      rgb_led_D7.show(0, hex_to_rgb('#00FF00'))
      await asleep_ms(5000)

      print("Humidifier: YELLOW")
      rgb_led_D7.show(0, hex_to_rgb('#FFFF00'))
      await asleep_ms(3000)

      print("Humidifier: RED")
      rgb_led_D7.show(0, hex_to_rgb('#FF0000'))
      await asleep_ms(2000)

      rgb_led_D7.show(0, hex_to_rgb('#000000'))
      await asleep_ms(100)
    else:
      rgb_led_D7.show(0, hex_to_rgb('#000000'))

async def setup():
  print('App started')
  create_task(task_led_blinky())
  create_task(temp_and_humid())
  create_task(heater())
  create_task(cooler())
  create_task(humidifier())

async def main():
  await setup()
  while True:
    await asleep_ms(100)

run_loop(main())