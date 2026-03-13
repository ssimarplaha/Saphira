import tkinter as tk 

root = tk.Tk()
root.title("Teaching Pendant - Xerox")
root.geometry("720x800")

current_view = "right_arm"

heading_frame = tk.Frame(root)
heading_frame.grid(row=0, column=0, columnspan=4, pady=10)

# Gives the Title
heading_lable = tk.Label(
    heading_frame,
    text = "Xerox",
    font = ("Arial", 46, "bold")
)
heading_lable.grid(row=0, column=0)

button_frame = tk.Frame(root)
button_frame.grid(row=1, column=0, columnspan=4, pady=10)

content_frame = tk.Frame(root)
content_frame.grid(row=2, column=0, columnspan=4)

root.grid_rowconfigure(2, weight=1) 
root.grid_columnconfigure(0, weight=1)

content_frame.grid_rowconfigure(0, weight=1)
content_frame.grid_columnconfigure(0, weight=1)

def right_arm():
    global current_view
    current_view = "right_arm"
    
    # Destroyes the window which are earlier and replace it with the choosen one.
    for widget in content_frame.winfo_children():
        widget.destroy()
    
    # content_frame for the J buttons for the movemen. it is the frame for holding all of them.
    label_frame_r = tk.Frame(content_frame)
    label_frame_r.grid(row=0, column=0,)
    
    # The grid_configuration is used to mkae it align with the resizing the window. Like if the window is made smaller or bigger the things will remain in the center.
    content_frame.grid_rowconfigure(0, weight=1)
    content_frame.grid_columnconfigure(0, weight=1)
    
    label_frame_r.grid_rowconfigure(0, weight=1) 
    label_frame_r.grid_rowconfigure(0, weight=1) 
    
    j_buttons(label_frame_r)
    
    right_label = tk.Label(label_frame_r,
                           text="Right Arm Selected",
                           font=("Arial", 16),
                           justify="center",
                           anchor="center"
    )
    right_label.grid(row=0, column=1, columnspan=2, pady=10, sticky="nsew")

def left_arm():
    global current_view
    current_view = "left_arm"
    
    for widget in content_frame.winfo_children():
        widget.destroy()
        
    label_frame_l = tk.Frame(content_frame)
    label_frame_l.grid(row=0, column=0,)
    
    content_frame.grid_rowconfigure(0, weight=1)
    content_frame.grid_columnconfigure(0, weight=1)
    
    label_frame_l.grid_rowconfigure(0, weight=1) 
    label_frame_l.grid_rowconfigure(0, weight=1) 
    
    j_buttons(label_frame_l)
    
    right_label = tk.Label(label_frame_l,
                           text="Left Arm Selected",
                           font=("Arial", 16),
                           justify="center",
                           anchor="center"
    )
    right_label.grid(row=0, column=1, columnspan=2, pady=10, sticky="nsew")

def both_arm():
    global current_view
    current_view = "both_arm"
    
    for widget in content_frame.winfo_children():
        widget.destroy()
        
    label_frame_b = tk.Frame(content_frame)
    label_frame_b.grid(row=0, column=0,)
    
    content_frame.grid_rowconfigure(0, weight=1)
    content_frame.grid_columnconfigure(0, weight=1)
    
    label_frame_b.grid_rowconfigure(0, weight=1) 
    label_frame_b.grid_rowconfigure(0, weight=1) 
    
    j_buttons(label_frame_b)

    right_label = tk.Label(label_frame_b, 
                           text="Both Arms Selected", 
                           font=("Arial", 16),
                           justify="center",
                           anchor="center"
    )
    right_label.grid(row=0, column=1, columnspan=2, pady=10, sticky="nsew")
    
def j_buttons(l_frame, start_row=2, start_column=2):
    # The Function is for all the buttons. Here the Commnand Function is still left to Asign.
    button_N_j1 = tk.Button(l_frame, 
                            text = "-X \n (J1)", 
                            font=("Arial", 16),
                            width=3, height=3,
    )
    button_N_j1.grid(row=start_row, column=start_column-2, columnspan=1, pady=10, padx=0)
    button_j1 = tk.Button(l_frame, 
                            text = "+X \n (J1)", 
                            font=("Arial", 16),
                            width=3, height=3,
    )
    button_j1.grid(row=start_row, column=start_column+1, columnspan=1, pady=10, padx=0)
    button_N_j2 = tk.Button(l_frame, 
                            text = "-Y \n (J2)", 
                            font=("Arial", 16),
                            width=3, height=3,
    )
    button_N_j2.grid(row=start_row+1, column=start_column-2, columnspan=1, pady=10, padx=0)
    button_j2 = tk.Button(l_frame, 
                            text = "+Y \n (J2)", 
                            font=("Arial", 16),
                            width=3, height=3,
    )
    button_j2.grid(row=start_row+1, column=start_column+1, columnspan=1, pady=10, padx=0)
    button_N_j3 = tk.Button(l_frame, 
                            text = "-Z \n (J3)", 
                            font=("Arial", 16),
                            width=3, height=3,
    )
    button_N_j3.grid(row=start_row+2, column=start_column-2, columnspan=1, pady=10, padx=0)
    button_j3 = tk.Button(l_frame, 
                            text = "+Z \n (J3)", 
                            font=("Arial", 16),
                            width=3, height=3,
    )
    button_j3.grid(row=start_row+2, column=start_column+1, columnspan=1, pady=10, padx=0)
    button_N_j4 = tk.Button(l_frame, 
                            text = "<-X \n (J4)", 
                            font=("Arial", 16),
                            width=3, height=3,
    )
    button_N_j4.grid(row=start_row+3, column=start_column-2, columnspan=1, pady=10, padx=0)
    button_j4 = tk.Button(l_frame, 
                            text = "X-> \n (J4)", 
                            font=("Arial", 16),
                            width=3, height=3,
    )
    button_j4.grid(row=start_row+3, column=start_column+1, columnspan=1, pady=10, padx=0)
    button_N_j5 = tk.Button(l_frame, 
                            text = "<-Y \n (J5)", 
                            font=("Arial", 16),
                            width=3, height=3,
    )
    button_N_j5.grid(row=start_row+4, column=start_column-2, columnspan=1, pady=10, padx=0)
    button_j5 = tk.Button(l_frame, 
                            text = "Y-> \n (J5)", 
                            font=("Arial", 16),
                            width=3, height=3,
    )
    button_j5.grid(row=start_row+4, column=start_column+1, columnspan=1, pady=10, padx=0)
    button_N_j6 = tk.Button(l_frame, 
                            text = "<-Z \n (J6)", 
                            font=("Arial", 16),
                            width=3, height=3,
    )
    button_N_j6.grid(row=start_row+5, column=start_column-2, columnspan=1, pady=10, padx=0)
    button_j6 = tk.Button(l_frame, 
                            text = "Z-> \n (J6)", 
                            font=("Arial", 16),
                            width=3, height=3,
    )
    button_j6.grid(row=start_row+5, column=start_column+1, columnspan=1, pady=10, padx=0)
    
    
button_main = tk.Button(button_frame, text="Left Arm",
                        font=("Arial", 21, "bold"),
                        width=15, height=2,
                        command=left_arm)
button_main.grid(row=0, column=0, padx=10)

button_cells = tk.Button(button_frame, text="Both Arms",
                         font=("Arial", 21, "bold"),
                         width=15, height=2,
                         command=both_arm)
button_cells.grid(row=0, column=1, padx=10)

button_pumps = tk.Button(button_frame, text="Right Arm",
                         font=("Arial", 21, "bold"),
                         width=15, height=2,
                         command=right_arm)
button_pumps.grid(row=0, column=2, padx=10)

quit_button = tk.Button(root, text="Shutdown Pendant",
                        command=root.destroy,
                        bg="red", fg="black")
quit_button.grid(row=3, column=0, padx=10)

root.mainloop()
