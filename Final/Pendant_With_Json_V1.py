import time
import pandas

class Controller:
    def __init__(self,button,value,button_id, arm_side, purpose=None):
        
        self.file_PATH = "/Users/simarsingh/Downloads/Code/Robots/RobotArm/Program/Xerox_Data.json"
        
        self.button_pressed_flag = False
        self.start_time = None
        self.f_time = 0.00
        self.button_id = button_id
        self.arm_side = arm_side
        self.purpose = purpose
        
        self.button = button
        self.value = value
        self.value_driver = value/3
        
        self.function_called_once = False #This will be used to call the fucntio once in the Loop!!
        
        self.button.bind("<ButtonPress-1>", self.button_pressed)
        self.button.bind("<ButtonRelease-1>", self.button_released)
        
    def button_pressed(self, event):
        self.start_time = time.time()
        self.button_pressed_flag = True
        print("Button is Pressed")
        
        self.update_press()
                
    def button_released(self, event):
        if self.start_time is not None:
            self.button_pressed_flag = False
            
            self.final_value = self.value_driver * self.f_time
            
            self.save_control(self.button_id, self.arm_side, True, None, self.final_value)

            print(f"The Joint value is : {self.final_value}")
            print("")
            
            self.function_called_once = False
            
            self.start_time = None

    def update_press(self):
        if not self.button_pressed_flag:
            return
        
        # if not self.function_called_once:
        #     self.servo_value = self.save_control(self.button_id, self.arm_side, False)
            
            #Converts the value to the negative for moving the servo backwards!!
            # if self.purpose == "N":
            #     if self.servo_value >= 0:
            #         self.servo_value *= -1
            #     elif self.servo <= 0 :
            #         pass
            # self.function_called_once = True
            
        self.servo_value = self.save_control(self.button_id, self.arm_side, False)
        
        print(self.servo_value)    
        
        if self.servo_value != 0:
            temp_time = self.servo_value / self.value_driver
            a_temp_time = time.time() - self.start_time
            self.f_time = a_temp_time + temp_time
            
        else:
            self.f_time = time.time() - self.start_time
        self.f_time = time.time() - self.start_time
        
        print(f"{self.f_time}")
        
        if self.f_time < 3:
            self.button.after(1, self.update_press)
            
            
    #Saves the value to the json file.           
    def save_control(self, button_id, arm_selected, give_value=None, i_value=None, f_value=None):
        initial_df = pandas.read_json(self.file_PATH)
        df = pandas.DataFrame(initial_df)

        if give_value:
            df.loc[button_id, arm_selected] = [f_value, i_value]  
            
            df.to_json(self.file_PATH, orient="records", indent=2) 
            
            print("Json Updated")
        else:
            value = df.loc[button_id, arm_selected]
        
            return value 
        
    def value_convert_to_robot(self, con_to, a):
        match con_to:
            case 7:
                return((97.27510103536333*a*a) + (484.2168969542078*a) + 375)
            case 8:
                return((65.88624172855444*a*a) + (496.13953907514997*a) + 457)
            case 9:
                return((75.15022530037545*a*a) + (-415.4154154154154*a) + 240)
            case 10:
                return((-24.399751661895937*a*a) + (-397.280288101994*a) + 240)
            case 11:
                return((106.0974848655058*a*a) + (-403.0081757473632*a) + 280)
            case 12:
                return(0)
            case 1:
                return((108.0743092089146*a*a) + (-435.5403706141332*a) + 235)
            case 2:
                return((191.6375286255629*a*a) + (362.9385201974945*a) + 170)
            case 3:
                return((81.6342814249971*a*a) + (-369.68374674436336*a) + 320)
            case 4:
                return((-63.51426583918972*a*a) + (336.4655658397655*a) + 400)
            case 5:
                return((-64.84568412787984*a*a) + (-306.8788980998693*a) + 350)
            case 6:
                return(0)
