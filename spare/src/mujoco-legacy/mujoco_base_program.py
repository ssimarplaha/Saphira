#This is the prorgam to Run the file once. Just to check the xml file runs well.

import numpy as np
import mujoco as mj
import time
from athena.paths import MODEL_PATH # type: ignore

def simulate_robot():
    model = mj.MjModel.from_xml_path(str(MODEL_PATH))
    data = mj.MjData(model)
        
        
    with mj.viewer.launch_passive(model, data) as viewer:
            while viewer.is_running():
                step_start = time.time()
                
                mj.mj_step(model, data)

                viewer.sync()

                time_until_next_step = model.opt.timestep - (time.time() - step_start)
                if time_until_next_step > 0:
                    time.sleep(time_until_next_step)
    
    print("Program Ended")


if __name__ == "__main__":
    simulate_robot()
