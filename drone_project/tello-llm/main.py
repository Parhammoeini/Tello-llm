# main.py
import json
import time
import logging
from drone import DroneController
from llm import plan_next_commands
from vision import analyze_frame
from metrics import Metrics
from safety import SafetyWatchdog

logging.basicConfig(level=logging.WARNING)
logging.getLogger("djitellopy").setLevel(logging.ERROR)
logging.getLogger("httpx").setLevel(logging.ERROR)
log = logging.getLogger(__name__)

def execute_command(drone: DroneController, cmd: dict) -> bool:
    c = cmd.get("cmd")
    print(f"  ▶ {c} {cmd}")
    try:
        if c == "takeoff":  drone.takeoff()
        elif c == "land":   drone.land(); return False
        elif c == "hover":  drone.hover(cmd.get("seconds", 2))
        elif c == "move":   drone.move(cmd.get("direction"), cmd.get("cm", 30))
        elif c == "rotate": drone.rotate(cmd.get("direction", "cw"), cmd.get("degrees", 90))
        else:
            print(f"  ⚠️ Unknown command: {c}")
    except Exception as e:
        print(f"  ❌ Failed: {e}")
        return False
    return True

def run_interactive():
    print("Starting drone...")
    drone = DroneController()
    drone.connect()
    
    # Initialize emergency watchdog ESC listener
    watchdog = SafetyWatchdog(drone)
    watchdog.start()
    
    drone.takeoff()
    metrics = Metrics()
    print("🚁 Airborne! Video feed active. Type your goal or 'land' to stop.\n")

    try:
        while True:
            watchdog.check()
            goal = input("🎯 Goal: ").strip()
            if not goal:
                continue
            if goal.lower() == 'land':
                break

            print("📸 Pulling active live frame for VLM processing...")
            frame = drone.get_frame()
            
            if frame is not None:
                vision_data = analyze_frame(frame, goal, drone.get_telemetry())
            else:
                print("⚠️ Camera frame unavailable! Using fallback blank state.")
                vision_data = {
                    "detected_objects": [],
                    "scene": "Camera stream frame capture failed.",
                    "confidence": 0.0
                }

            print(f"👁️ Vision Analysis: {vision_data.get('scene', 'No description')}")

            # Measure LLM latency
            llm_start = time.time()
            commands = plan_next_commands(goal, drone.get_telemetry(), vision_data)
            llm_time = time.time() - llm_start

            if not commands:
                print("⚠️ No commands returned. Try rephrasing.")
                continue

            print(f"🤖 {commands} (LLM: {round(llm_time*1000)}ms)")

            # Measure execution latency
            exec_start = time.time()
            success = True
            for cmd in commands:
                watchdog.check()
                cmd_start = time.time()
                result = execute_command(drone, cmd)
                cmd_time = round((time.time() - cmd_start) * 1000)
                print(f"  ⏱ cmd took {cmd_time}ms")
                if not result:
                    success = False
                    break
            exec_time = time.time() - exec_start

            # Record metrics
            metrics.record(goal, commands, llm_time, exec_time, success)
            print(f"⏱ LLM: {round(llm_time*1000)}ms | Exec: {round(exec_time*1000)}ms | Total: {round((llm_time+exec_time)*1000)}ms")

    except InterruptedError:
        print("\n🚨 Execution Interrupted via safety system!")
    finally:
        print("Landing...")
        drone.land()
        metrics.summary()
        metrics.save()

if __name__ == "__main__":
    run_interactive()