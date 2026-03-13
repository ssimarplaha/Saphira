import time
from pynput import keyboard
import mujoco
import mujoco.viewer
import numpy as np

EXIT_PROGRAM = False

MODEL_PATH = "/Users/simarsingh/Downloads/Code/Robots/RobotArm/XML/scene.xml"
LEFT_SHOULDER_NAME = "L_Shoulder"
# LEFT_SHOULDER_TORQUE = -3.33

def on_key_press(key):
    global EXIT_PROGRAM
    if hasattr(key, 'char') and key.char == 'q':
        EXIT_PROGRAM = True

def main():
    model = mujoco.MjModel.from_xml_path(MODEL_PATH)
    data = mujoco.MjData(model)

    left_shoulder_id = mujoco.mj_name2id(
        model,
        mujoco.mjtObj.mjOBJ_ACTUATOR,
        LEFT_SHOULDER_NAME
    )

    if left_shoulder_id == -1:
        raise ValueError(f"Actuator '{LEFT_SHOULDER_NAME}' not found in the model.")

    listener = keyboard.Listener(on_press=on_key_press)
    listener.start()

    with mujoco.viewer.launch_passive(model, data) as viewer:
        while viewer.is_running() and not EXIT_PROGRAM:
            step_start = time.time()
            
            mujoco.mj_step(model, data)

            with viewer.lock():
                viewer.opt.flags[mujoco.mjtVisFlag.mjVIS_CONTACTPOINT] = int(data.time % 2)

                # data.ctrl[left_shoulder_id] = LEFT_SHOULDER_TORQUE

            pi = np.pi
            data.qpos = [-3*pi/2, pi/2, pi/2, 3*pi/2, 3*pi/2, 0, 3*pi/2, -pi/2, pi/2, 3*pi/2, 3*pi/2, 0]

            qpos0 = data.qpos.copy()
            target = data.body("left/Elbow_Link").xpos
            print("Target => ", target)

            print("Results")
            mujoco.mj_resetDataKeyframe(model, data, 1)
            mujoco.mj_forward(model, data)
            init_point = data.body("left/Elbow_Link").xpos.copy()

            data.qpos = qpos0
            mujoco.mj_forward(model, data)
            result_point = data.body("left/Elbow_Link").xpos.copy()
            
            print("initial point =>", init_point)
            print("Desire point =>", result_point, "\n")    
            
            viewer.sync()

            time_until_next_step = model.opt.timestep - (time.time() - step_start)
            if time_until_next_step > 0:
                time.sleep(time_until_next_step)

    print("Program Ended")
    listener.stop()

if __name__ == "__main__":
    main()
