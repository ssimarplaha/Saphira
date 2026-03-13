import time
from pynput import keyboard
import mujoco
import mujoco.viewer
import numpy as np
from Kinematics.IK_Solver import GaussNewtonIK

EXIT_PROGRAM = False

MODEL_PATH = "/Users/simarsingh/Downloads/Code/Robots/RobotArm/XML/scene.xml"

model = mujoco.MjModel.from_xml_path(MODEL_PATH)
data = mujoco.MjData(model)

jacp = np.zeros((3, model.nv)) #Placeholder for the Jacobian (position)
jacr = np.zeros((3, model.nv)) #Placeholder for the Jacobian (rotation)
step_size = 0.5
tol = 0.01
alpha = 0.5 # Regularization parameter to handle Jacobian singularity
init_q = [0.0, 0.0, 0.0, 0.0, 0.0, 0.0]

ik = GaussNewtonIK(model, data, step_size, tol, alpha, jacp, jacr)

goal = [1, 1, 1] #Traget in the 3D space (meters)


LEFT_SHOULDER_NAME = "L_Shoulder"
# LEFT_SHOULDER_TORQUE = -3.33

def main():
    left_shoulder_id = mujoco.mj_name2id(
        model,
        mujoco.mjtObj.mjOBJ_ACTUATOR,
        LEFT_SHOULDER_NAME
    )

    if left_shoulder_id == -1:
        raise ValueError(f"Actuator '{LEFT_SHOULDER_NAME}' not found in the model.")

    with mujoco.viewer.launch_passive(model, data) as viewer:
        while viewer.is_running() and not EXIT_PROGRAM:
            step_start = time.time()
            
            mujoco.mj_step(model, data)
            
            init_q = np.zeros(model.nq)
            body_id = mujoco.mj_name2id(
                model,
                mujoco.mjtObj.mjOBJ_ACTUATOR,
                "L_Hand"
            )

            #Solve IK Problem
            ik.calculate(goal, init_q, body_id)
            
            # The optimized joint angles will be stored in data.qpos
            print("Optimized Joint Angles:", data.qpos)

            # Verify the final position
            mujoco.mj_forward(model, data)
            final_position = data.body(body_id).xpos
            print("Final End-Effector Position:", final_position)
            
            viewer.sync()

            time_until_next_step = model.opt.timestep - (time.time() - step_start)
            if time_until_next_step > 0:
                time.sleep(time_until_next_step)

    print("Program Ended")

if __name__ == "__main__":
    main()
