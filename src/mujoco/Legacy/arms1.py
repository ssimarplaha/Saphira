import glfw
import mujoco
import numpy as np
import time
from athena.paths import MODEL_PATH

# ---------- Global variables for mouse interaction ----------
button_left = False
button_right = False
button_middle = False
last_x = 0
last_y = 0

# We'll define these globally so we can access them in the callbacks.
model = None
data = None
scene = None
cam = None


def mouse_button_callback(window, button, action, mods):
    """
    Handle mouse button presses for rotating, zooming, panning the camera.
    """
    global button_left, button_right, button_middle, last_x, last_y

    if button == glfw.MOUSE_BUTTON_LEFT:
        button_left = (action == glfw.PRESS)
    elif button == glfw.MOUSE_BUTTON_RIGHT:
        button_right = (action == glfw.PRESS)
    elif button == glfw.MOUSE_BUTTON_MIDDLE:
        button_middle = (action == glfw.PRESS)

    # Store the cursor position to measure drag distances
    last_x, last_y = glfw.get_cursor_pos(window)


def mouse_move_callback(window, xpos, ypos):
    """
    When the mouse moves, if a mouse button is held, move the camera accordingly.
    """
    global last_x, last_y, button_left, button_right, button_middle
    global model, scene, cam

    # Calculate the distance the mouse moved since the last callback
    dx = xpos - last_x
    dy = ypos - last_y
    last_x, last_y = xpos, ypos

    # Sensitivity factor (tweak to your liking)
    sensitivity = 0.005

    # Rotate camera (left-click drag)
    if button_left:
        mujoco.mjv_moveCamera(
            model,
            mujoco.mjtMouse.mjMOUSE_ROTATE_V,   # vertical plane rotation
            dx * sensitivity,
            dy * sensitivity,
            scene,
            cam
        )
    # Zoom (right-click drag)
    elif button_right:
        mujoco.mjv_moveCamera(
            model,
            mujoco.mjtMouse.mjMOUSE_ZOOM,
            dx * sensitivity,
            dy * sensitivity,
            scene,
            cam
        )
    # Pan (middle-click drag)
    elif button_middle:
        mujoco.mjv_moveCamera(
            model,
            mujoco.mjtMouse.mjMOUSE_MOVE_V,
            dx * sensitivity,
            dy * sensitivity,
            scene,
            cam
        )


def scroll_callback(window, x_offset, y_offset):
    """
    Use the scroll wheel to zoom in/out as well.
    """
    global model, scene, cam
    # Positive y_offset = scroll up; negative = scroll down
    mujoco.mjv_moveCamera(
        model,
        mujoco.mjtMouse.mjMOUSE_ZOOM,
        0.0,
        -0.05 * y_offset,  # zoom step
        scene,
        cam
    )


def main():
    global model, data, scene, cam

    # 1) Initialize GLFW
    if not glfw.init():
        raise RuntimeError("Could not initialize GLFW")

    # 2) Create a window on the main thread
    glfw.window_hint(glfw.DOUBLEBUFFER, glfw.TRUE)
    window = glfw.create_window(1400, 1000, "MuJoCo Random Motion Demo", None, None)
    if not window:
        glfw.terminate()
        raise RuntimeError("Could not create GLFW window")

    glfw.make_context_current(window)

    # Set GLFW callbacks for mouse interaction
    glfw.set_mouse_button_callback(window, mouse_button_callback)
    glfw.set_cursor_pos_callback(window, mouse_move_callback)
    glfw.set_scroll_callback(window, scroll_callback)
    # (Keyboard callbacks optional if you want to do more)

    # 3) Load a humanoid model. Update path if needed.
    model = mujoco.MjModel.from_xml_path(str(MODEL_PATH))
    data  = mujoco.MjData(model)

    # 4) Create MuJoCo visualization objects
    context = mujoco.MjrContext(model, mujoco.mjtFontScale.mjFONTSCALE_150.value)
    scene   = mujoco.MjvScene(model, maxgeom=2000)
    cam     = mujoco.MjvCamera()

    # 5) Set up MjvOption (required in MuJoCo 2.3+)
    option = mujoco.MjvOption()
    mujoco.mjv_defaultOption(option)
    perturb = None

    # 6) Optional: tweak the camera’s starting view
    cam.azimuth   = 110
    cam.elevation = -5
    cam.distance  = 3.5
    cam.lookat[0] = -0.9
    cam.lookat[1] = 2.5
    cam.lookat[2] = 0.
    
    LeftShoulder = "L_Shoulder"  
    LeftShoulder_ID = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_ACTUATOR, LeftShoulder)
    LeftUpperArm = "L_UpperArm"
    LeftUpperArm_ID = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_ACTUATOR, LeftUpperArm)
    LeftElbow = "L_Elbow"
    LeftElbow_ID = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_ACTUATOR, LeftElbow)
    LeftLowerArm= "L_LowerArm"
    LeftLowerArm_ID = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_ACTUATOR, LeftLowerArm)
    LeftWrist = "L_Wrist"
    LeftWrist_ID = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_ACTUATOR, LeftWrist)
    LeftHand = "L_Hand"
    LeftHand_ID = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_ACTUATOR, LeftHand)
    
    RightShoulder = "R_Shoulder"
    RightShoulder_ID = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_ACTUATOR, RightShoulder)
    RightUpperArm = "R_UpperArm"
    RightUpperArm_ID = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_ACTUATOR, RightUpperArm)
    RightElbow = "R_Elbow"
    RightElbow_ID = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_ACTUATOR, RightElbow)
    RightLowerArm = "R_LowerArm"
    RightLowerArm_ID = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_ACTUATOR, RightLowerArm)
    RightWrist = "R_Wirst"
    RightWrist_ID = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_ACTUATOR, RightWrist)
    RightHand = "R_Hand"
    RightHand_ID = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_ACTUATOR, RightHand)

    # 7) Forward the model once to ensure data is updated
    mujoco.mj_forward(model, data)

    print("Starting simulation. Close the window to exit.\n"
          "Controls:\n"
          "  - Left-click & drag to rotate camera\n"
          "  - Right-click & drag to zoom\n"
          "  - Middle-click & drag to pan\n"
          "  - Scroll wheel also zooms in/out\n")
    t0 = time.time()

    # 8) Main Loop
    while not glfw.window_should_close(window):
        # (a) Apply random torques to each actuator
        #     model.nu = number of actuators
        #     data.ctrl has length = model.nu
        elapsed = time.time() - t0
        
        data.ctrl[LeftShoulder_ID] = -3.33
        data.ctrl[LeftWrist_ID] = 1.49
        data.ctrl[LeftUpperArm_ID] = 10 * np.sin(0.8 * np.pi * 1 * elapsed)
        
        data.ctrl[RightShoulder_ID] = -3.33
        data.ctrl[RightWrist_ID] = 1.69
        data.ctrl[RightUpperArm_ID] = 10 * np.sin(0.8 * np.pi * 1 * elapsed)

        # (b) Step the simulation
        mujoco.mj_step(model, data)

        # (c) Get the *framebuffer* size for correct rendering on macOS (Retina)
        fb_width, fb_height = glfw.get_framebuffer_size(window)

        # (d) Update the scene
        mujoco.mjv_updateScene(
            model,
            data,
            option,
            perturb,
            cam,
            mujoco.mjtCatBit.mjCAT_ALL.value,
            scene
        )

        # (e) Render
        viewport = mujoco.MjrRect(0, 0, fb_width, fb_height)
        mujoco.mjr_render(viewport, scene, context)

        # (f) Swap buffers
        glfw.swap_buffers(window)
        glfw.poll_events()

        # (g) Control the speed (remove or reduce for faster)
        time.sleep(0.01)

    # 9) Clean up
    glfw.terminate()


if __name__ == "__main__":
    main()
