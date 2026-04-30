#include <Wire.h>
#include <Adafruit_PWMServoDriver.h>

Adafruit_PWMServoDriver pwm = Adafruit_PWMServoDriver();

const uint8_t CHANNEL_COUNT = 16;
const int PWM_MIN = 100;
const int PWM_MAX = 600;
const int NEUTRAL_PWM = 375;
const unsigned long WATCHDOG_TIMEOUT_MS = 750;
const size_t LINE_BUFFER_SIZE = 48;

char lineBuffer[LINE_BUFFER_SIZE];
size_t lineLength = 0;
unsigned long lastCommandMs = 0;
bool outputActive = false;

void setup() {
  Serial.begin(115200);
  Serial.setTimeout(20);

  Wire.begin();
  pwm.begin();
  pwm.setPWMFreq(50);
  delay(10);

  neutralAll();
  lastCommandMs = millis();
  Serial.println("OK,READY");
}

void loop() {
  readSerialLines();

  if (outputActive && millis() - lastCommandMs > WATCHDOG_TIMEOUT_MS) {
    neutralAll();
    outputActive = false;
    Serial.println("ERR,TIMEOUT");
  }
}

void readSerialLines() {
  while (Serial.available() > 0) {
    char value = Serial.read();

    if (value == '\r') {
      continue;
    }

    if (value == '\n') {
      lineBuffer[lineLength] = '\0';
      handleLine(lineBuffer);
      lineLength = 0;
      continue;
    }

    if (lineLength >= LINE_BUFFER_SIZE - 1) {
      lineLength = 0;
      Serial.println("ERR,LINE_TOO_LONG");
      continue;
    }

    lineBuffer[lineLength] = value;
    lineLength++;
  }
}

void handleLine(char *line) {
  trimLine(line);
  if (line[0] == '\0') {
    return;
  }

  lastCommandMs = millis();

  if (strcmp(line, "PING") == 0) {
    Serial.println("PONG");
    return;
  }

  if (strcmp(line, "H") == 0) {
    Serial.println("OK,H");
    return;
  }

  if (strcmp(line, "S") == 0) {
    neutralAll();
    outputActive = false;
    Serial.println("OK,S");
    return;
  }

  if (strcmp(line, "OFF") == 0) {
    offAll();
    outputActive = false;
    Serial.println("OK,OFF");
    return;
  }

  if (line[0] == 'P' && line[1] == ',') {
    handlePwmCommand(line, true);
    return;
  }

  if (line[0] == 'N' && line[1] == ',') {
    handlePwmCommand(line, false);
    return;
  }

  Serial.println("ERR,UNKNOWN_COMMAND");
}

void handlePwmCommand(char *line, bool activateOutput) {
  char *command = strtok(line, ",");
  char *channelToken = strtok(NULL, ",");
  char *pulseToken = strtok(NULL, ",");
  char *extraToken = strtok(NULL, ",");
  int channel = 0;
  int pulse = 0;

  if (
    command == NULL ||
    (strcmp(command, "P") != 0 && strcmp(command, "N") != 0) ||
    extraToken != NULL ||
    !parseInteger(channelToken, channel) ||
    !parseInteger(pulseToken, pulse)
  ) {
    Serial.println("ERR,BAD_PWM_COMMAND");
    return;
  }

  if (channel < 0 || channel >= CHANNEL_COUNT) {
    Serial.println("ERR,BAD_CHANNEL");
    return;
  }

  if (pulse < PWM_MIN || pulse > PWM_MAX) {
    Serial.println("ERR,BAD_PWM");
    return;
  }

  pwm.setPWM(channel, 0, pulse);
  outputActive = activateOutput;

  Serial.print("OK,");
  Serial.print(command);
  Serial.print(",");
  Serial.print(channel);
  Serial.print(",");
  Serial.println(pulse);
}

bool parseInteger(const char *token, int &output) {
  if (token == NULL || token[0] == '\0') {
    return false;
  }

  char *endPtr = NULL;
  long value = strtol(token, &endPtr, 10);
  if (endPtr == NULL || endPtr[0] != '\0') {
    return false;
  }

  output = (int)value;
  return true;
}

void neutralAll() {
  for (uint8_t channel = 0; channel < CHANNEL_COUNT; channel++) {
    pwm.setPWM(channel, 0, NEUTRAL_PWM);
  }
}

void offAll() {
  for (uint8_t channel = 0; channel < CHANNEL_COUNT; channel++) {
    pwm.setPWM(channel, 0, 0);
  }
}

void trimLine(char *line) {
  size_t length = strlen(line);
  while (length > 0 && isLineWhitespace(line[length - 1])) {
    line[length - 1] = '\0';
    length--;
  }

  size_t start = 0;
  while (line[start] != '\0' && isLineWhitespace(line[start])) {
    start++;
  }

  if (start > 0) {
    memmove(line, line + start, strlen(line + start) + 1);
  }
}

bool isLineWhitespace(char value) {
  return value == ' ' || value == '\t' || value == '\n' || value == '\r';
}
