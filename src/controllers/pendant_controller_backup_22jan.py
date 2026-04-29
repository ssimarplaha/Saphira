import tkinter
import time

class Controller:
    def __init__(self, button, min_value, max_value, root):
        self.root = root
        self.joint_values = {}
        
        self.min_value = min_value
        self.max_value = max_value
        self.button = button
        
        self.increase_multiple = max_value/3
        self.decrease_multiple = min_value/3
        
        self.is_pressed = False
        self.pressed_time = None
        self.check_time_interval = 100
        
    def button_pressed(self,button,event):
        self.is_pressed = True
        self.pressed_time = time.time()
        self.check_hold(button)  # Start checking hold duration
        print("Button pressed!")
        
    def button_released(self, button,event):
        if self.pressed_time is not None:
            hold_duration = time.time() - self.press_time
            self.is_pressed = False  # Mark as no longer held
            
            print(f"Button {button} held for {hold_duration:.2f} seconds!")
            
            self.joint_values[button] = hold_duration
            self.press_time = None  # Reset the press time
        
    def still_hold(self, button):
        if button in ["J12","J22","J32","J42","512","J62"]:
            if self.is_pressed is True:
                hold_duration = ((self.pressed_time - time.time())*self.increase_multiple)
                self.root.after(self.check_time_interval, self.still_hold)
                
        elif button in ["J11","J21","J31","J41","51","J61"]:
            if self.is_pressed is True:
                hold_duration = ((self.pressed_time - time.time())*self.decrease_multiple)
                self.root.after(self.check_time_interval, self.still_hold)
