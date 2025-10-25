# ==============================================
# พัทธดนย์ แก้วกัลยา 6604101358
# Mini Project 3 : Ingest MT5 Tick/Position Simulation → QuestDB
# ==============================================

import threading        # ใช้รันหลายบอทพร้อมกัน (multi-thread)
import time             # ใช้ delay และสร้าง timestamp
import random           # ใช้สุ่มค่าราคา/กำไร
import requests         # ใช้ส่งคำสั่ง HTTP ไปยัง QuestDB
from datetime import datetime

# ---------------- MT5Bot Simulation Class ----------------
class MT5BotSim:
    # URL สำหรับส่ง SQL query เข้า QuestDB (port 9000)
    QUESTDB_EXEC_URL = "http://localhost:9000/exec"

    def __init__(self, symbol="EURUSD", n_positions=3):
        # กำหนดคู่เงิน (symbol) และจำนวน position ต่อรอบ
        self.symbol = symbol
        self.n_positions = n_positions

    # ---------- Simulate Position ----------
    def simulate_position(self, pos_type="buy"):
        """
        สร้าง position จำลอง (ปลอม) สำหรับส่งไปเก็บใน QuestDB
        มีข้อมูลคล้าย MT5 positions: symbol, ticket, type, volume, price, profit
        """

        # inner class สำหรับเก็บข้อมูล position
        class FakePosition:
            def __init__(self, symbol, ticket, pos_type, volume, price_open, price_current, profit):
                self.symbol = symbol
                self.ticket = int(ticket)
                self.type = pos_type
                self.volume = float(volume)
                self.price_open = float(price_open)
                self.price_current = float(price_current)
                self.profit = float(profit)

        # ticket = เลขอ้างอิง order (สุ่มจากเวลาปัจจุบัน)
        ticket = int(time.time() * 1000) % 100000 + random.randint(1, 999)
        volume = round(random.uniform(0.01, 0.05), 2)  # ปริมาณล็อต (0.01 - 0.05)

        # จำลองราคาแบบง่าย ๆ
        if "USD" in self.symbol and "XAU" not in self.symbol:
            # กรณีคู่เงินปกติ เช่น EURUSD, GBPUSD
            price_open = round(random.uniform(1.10, 1.20), 5)
            price_current = round(price_open + random.uniform(-0.005, 0.005), 5)
            profit = round((price_current - price_open) * volume * 100000, 2)
        else:
            # กรณีทองคำ XAUUSD ราคาจะอยู่หลักพัน
            price_open = round(random.uniform(1900, 2000), 1)
            price_current = round(price_open + random.uniform(-5, 5), 1)
            profit = round((price_current - price_open) * volume * 100, 2)

        # ถ้าเป็น Sell ให้กำไรเป็นค่าติดลบ
        if pos_type == "sell":
            profit = -profit

        # คืนค่า object FakePosition ออกไป
        return FakePosition(self.symbol, ticket, pos_type, volume, price_open, price_current, profit)

    # ---------- QuestDB Logging ----------
    def save_position_to_questdb(self, position):
        """
        บันทึกข้อมูล position ลงใน QuestDB ผ่าน HTTP endpoint /exec
        โดยใช้ SQL INSERT
        """

        # สร้าง timestamp หน่วย microseconds (ใช้กับ QuestDB ได้)
        timestamp_us = int(time.time() * 1000000)

        # สร้างคำสั่ง SQL INSERT
        query = f"""
        INSERT INTO positions 
        VALUES(
            '{position.symbol}',      -- สัญลักษณ์คู่เงิน
            {position.ticket},        -- หมายเลขออเดอร์
            '{position.type}',        -- ประเภท buy/sell
            {position.volume},        -- ปริมาณ
            {position.price_open},    -- ราคาเปิด
            {position.price_current}, -- ราคาปัจจุบัน
            {position.profit},        -- กำไร/ขาดทุน
            {timestamp_us}            -- เวลา (time series)
        )
        """

        try:
            # ส่งคำสั่ง SQL ผ่าน HTTP GET ไปยัง QuestDB
            r = requests.get(self.QUESTDB_EXEC_URL, params={'query': query})

            if r.status_code == 200:
                result = r.json()
                # ถ้า QuestDB ส่ง error กลับมา
                if 'error' in result:
                    print(f"[{self.symbol}] Error: {result['error']}")
                else:
                    print(f"[{self.symbol}] ✓ Position {position.ticket} saved | Profit: {position.profit:.2f}")
            else:
                print(f"[{self.symbol}] Failed: status={r.status_code}, {r.text}")

        except Exception as e:
            print(f"[{self.symbol}] Exception: {e}")

    # ---------- Run Simulation Loop ----------
    def run(self):
        """
        วนรันจำลองการสร้าง positions (ทั้ง buy/sell)
        แล้วบันทึกต่อเนื่องลงฐานข้อมูล QuestDB
        """
        print(f"[{self.symbol}] Bot started...")
        while True:
            for _ in range(self.n_positions):
                # จำลอง buy position
                pos_buy = self.simulate_position("buy")
                self.save_position_to_questdb(pos_buy)

                time.sleep(0.5)  # หน่วงเล็กน้อยระหว่างแต่ละ position

                # จำลอง sell position
                pos_sell = self.simulate_position("sell")
                self.save_position_to_questdb(pos_sell)

                time.sleep(0.5)

            # เว้นช่วงก่อนเริ่มรอบใหม่
            time.sleep(2)


# ---------------- Main: MultiThread Simulation ----------------
if __name__ == "__main__":
    # กำหนดสัญลักษณ์ที่ต้องการรันพร้อมกัน
    symbols = ["EURUSD", "XAUUSD", "GBPUSD"]
    bots = []

    print("=" * 60)
    print("MT5 Position Logger Simulation")
    print("=" * 60)
    print(f"QuestDB: http://127.0.0.1:9000")
    print(f"Symbols: {', '.join(symbols)}")
    print(f"Positions per round: 3 buys + 3 sells per symbol")
    print("=" * 60)

    # สร้าง thread สำหรับแต่ละ symbol
    for sym in symbols:
        bot = MT5BotSim(symbol=sym, n_positions=3)
        t = threading.Thread(target=bot.run, daemon=True)  # ใช้ daemon เพื่อหยุดพร้อม main
        t.start()
        bots.append(t)
        time.sleep(0.2)  # หน่วงเล็กน้อยก่อนเริ่มบอทถัดไป

    print("\n✓ All bots running... Press Ctrl+C to stop.\n")

    # main thread คอยเปิดค้างไว้เพื่อให้บอททำงาน
    try:
        while True:
            time.sleep(10)
    except KeyboardInterrupt:
        print("\n\nSimulation stopped.")
        print("Check your data: http://127.0.0.1:9000/index.html")
