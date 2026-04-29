def main():
    print("This Program converts the 2 values from one data to other in non linear way!!")
    
    a1 = get_float(input("Enter a: ")) #110
    b1 = get_float(input("Enter b: ")) #380
    c1 = get_float(input("Enter c: ")) #535
    a = get_float(input("Enter a1: ")) #-3.33
    b = get_float(input("Enter b2: ")) #0
    c = get_float(input("Enter c3: ")) #1.57
    
    step1(a,b,c,a1,b1,c1)
    
def step1(a,b,c,a1,b1,c1):
    s1 = (a*a) #(-3.33*-3.33)
    s2 = (c*c) #(1.57*1.57)
    s3 = step2(a1,b1) #(110-380)
    s4 = step2(c1,b1) #(535-380)
    
    step3(s1,s2,s3,s4,a,c, b1)
    
def step2(a,b):
    s1 = a - b
    return s1
    
def step3(s1,s2,s3,s4,a,c,l1):
    a1 = s1 * c 
    a2 = a * c
    a3 = s3 * c
    
    b1 = s2 * (-a)
    b2 = c * (-a)
    b3 = s4 * (-a)
    
    c1 = step4(a1,a2,a3,b1,b2,b3)
    
    f1 = ((s4-(c1*s2))/c)
    
    print(f"\nThe Equation is ->  {c1}X^2 + {f1}X + {l1}")
    
def step4(a1,a2,a3,b1,b2,b3):
    c1 = a1+b1
    c2 = a2+b2
    c3 = a3+b3
    
    s1 = c3/c1
    
    return s1

def get_float(prompt):
    while True:  # Keep asking until a valid float is entered
        try:
            return float(input(prompt))  # Return the valid float
        except ValueError:
            print("Invalid input. Please enter a valid float number.")
    
    

if __name__ == "__main__":
    main()
