import time
from pynput import keyboard
import mujoco
import mujoco.viewer
import numpy as np

# Global variables to handle program exit
EXIT_PROGRAM = False

# Configuration constants
MODEL_PATH = "/Users/simarsingh/Downloads/Code/Robots/RobotArm/XML/scene.xml"
LEFT_SHOULDER_NAME = "L_Shoulder"
LEFT_SHOULDER_TORQUE = -3.33

def on_key_press(key):
    """
    Keyboard callback function to detect key presses.
    If the 'q' key is pressed, sets EXIT_PROGRAM to True to stop the simulation.
    """
    global EXIT_PROGRAM
    # Safely check if the key pressed has a 'char' attribute (i.e., is a regular key)
    if hasattr(key, 'char') and key.char == 'q':
        EXIT_PROGRAM = True

def main():
    """
    Main function to load the MuJoCo model, set up the viewer, run the simulation,
    and cleanly exit based on user input.
    """
    # 1. Load the MuJoCo model and data
    model = mujoco.MjModel.from_xml_path(MODEL_PATH)
    data = mujoco.MjData(model)

    # 2. Find the actuator ID for the left shoulder
    left_shoulder_id = mujoco.mj_name2id(
        model,
        mujoco.mjtObj.mjOBJ_ACTUATOR,   # Correct enum for actuators
        LEFT_SHOULDER_NAME
    )

    if left_shoulder_id == -1:
        raise ValueError(f"Actuator '{LEFT_SHOULDER_NAME}' not found in the model.")

    # 3. Set up keyboard listener in a separate thread
    listener = keyboard.Listener(on_press=on_key_press)
    listener.start()

    # 4. Launch the passive viewer context
    with mujoco.viewer.launch_passive(model, data) as viewer:
        while viewer.is_running() and not EXIT_PROGRAM:
            step_start = time.time()
            
            # Advance the simulation by one step
            mujoco.mj_step(model, data)

            # Acquire the viewer lock before modifying visualization or control data
            with viewer.lock():
                # Example visualization tweak: toggle contact points every other second
                viewer.opt.flags[mujoco.mjtVisFlag.mjVIS_CONTACTPOINT] = int(data.time % 2)

                # Apply torque to the left shoulder actuator
                data.ctrl[left_shoulder_id] = LEFT_SHOULDER_TORQUE

            # Sync the viewer to reflect updated simulation data
            viewer.sync()

            # Sleep for the remainder of the MuJoCo timestep, ensuring real-time pacing
            time_until_next_step = model.opt.timestep - (time.time() - step_start)
            if time_until_next_step > 0:
                time.sleep(time_until_next_step)

    # 5. Clean up
    print("Program Ended")
    listener.stop()

if __name__ == "__main__":
    main()
