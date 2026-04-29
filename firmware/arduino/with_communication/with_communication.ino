#include <Wire.h>
#include <Adafruit_PWMServoDriver.h>

// Create a PCA9685 driver instance on the default I2C address (0x40).
Adafruit_PWMServoDriver pwm = Adafruit_PWMServoDriver();

void setup() {
  Serial.begin(9600);

  Wire.begin();
  pwm.begin();
  pwm.setPWMFreq(50); // 50 Hz for servos
}

void loop() {
  if (Serial.available() > 0) {
    // Use String to store the data read from Serial
    String input = Serial.readStringUntil('\n'); // Read data until newline
    input.trim(); // Remove any extra whitespace or newline characters
    String part1 = split(input, ',', 0);
    String part2 = split(input, ',', 1);
    
    // Serial.println(part1);
    // Serial.println(part2);
    
    int servoChannel = part1.toInt();
    float val = part2.toFloat();

    Serial.println(servoChannel);
    Serial.println(val);

    pwm.setPWM(servoChannel, 0, val);

    // Serial.println(input);
  }
}

String split(String data, char delimiter, int index) {
  int start = 0;
  int end = data.indexOf(delimiter, start);
  int count = 0;

  while (end != -1) {
    if (count == index) {
      return data.substring(start, end);
    }
    count++;
    start = end + 1;
    end = data.indexOf(delimiter, start);
  }

  if (count == index) {
    return data.substring(start);
  }

  return ""; // Return empty string if index is out of range
}
