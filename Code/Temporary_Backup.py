import cv2
import mediapipe as mp

mp_pose = mp.solutions.pose
mp_hands = mp.solutions.hands
mp_drawing = mp.solutions.drawing_utils

BODY_LANDMARKS = [
    mp_pose.PoseLandmark.LEFT_SHOULDER,
    mp_pose.PoseLandmark.RIGHT_SHOULDER,
    mp_pose.PoseLandmark.LEFT_ELBOW,
    mp_pose.PoseLandmark.RIGHT_ELBOW,
    mp_pose.PoseLandmark.LEFT_WRIST,
    mp_pose.PoseLandmark.RIGHT_WRIST
]

BODY_CONNECTIONS = [
    (mp_pose.PoseLandmark.LEFT_SHOULDER, mp_pose.PoseLandmark.LEFT_ELBOW),
    (mp_pose.PoseLandmark.LEFT_ELBOW, mp_pose.PoseLandmark.LEFT_WRIST),
    (mp_pose.PoseLandmark.RIGHT_SHOULDER, mp_pose.PoseLandmark.RIGHT_ELBOW),
    (mp_pose.PoseLandmark.RIGHT_ELBOW, mp_pose.PoseLandmark.RIGHT_WRIST),
    (mp_pose.PoseLandmark.LEFT_SHOULDER, mp_pose.PoseLandmark.RIGHT_SHOULDER)  
]

def custom_draw_body_landmarks(image, landmarks):
    height, width, _ = image.shape
    landmark_coords = {}

    for idx, landmark in enumerate(landmarks.landmark):
        if idx in [lm.value for lm in BODY_LANDMARKS]:
            x, y, z = int(landmark.x * width), int(landmark.y * height), landmark.z
            cv2.circle(image, (x, y), 5, (0, 255, 0), -1)  # Green dot
            landmark_coords[idx] = (x, y, z)

    for connection in BODY_CONNECTIONS:
        start_idx = connection[0].value
        end_idx = connection[1].value
        start_landmark = landmarks.landmark[start_idx]
        end_landmark = landmarks.landmark[end_idx]

        x1, y1, z1 = int(start_landmark.x * width), int(start_landmark.y * height), start_landmark.z
        x2, y2, z2 = int(end_landmark.x * width), int(end_landmark.y * height), end_landmark.z

        cv2.line(image, (x1, y1), (x2, y2), (255, 0, 0), 2)  # Blue line

    return landmark_coords

cap = cv2.VideoCapture(0)

with mp_pose.Pose(
    static_image_mode=False, 
    min_detection_confidence=0.5,
    min_tracking_confidence=0.5) as pose, (
    mp_hands.Hands(
        static_image_mode=False, 
        max_num_hands=2, 
        min_detection_confidence=0.7, 
        min_tracking_confidence=0.7)) as hands:

    while cap.isOpened():
        success, image = cap.read()
        if not success:
            print("Ignoring empty camera frame.")
            continue
        
        image.flags.writeable = False
        rgb_image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)

        pose_results = pose.process(rgb_image)
        hand_results = hands.process(rgb_image)

        image.flags.writeable = True
        image = cv2.cvtColor(rgb_image, cv2.COLOR_RGB2BGR)

        if pose_results.pose_landmarks:
            landmark_coords = custom_draw_body_landmarks(image, pose_results.pose_landmarks)
            print(landmark_coords)

        if hand_results.multi_hand_landmarks:
            for hand_landmarks in hand_results.multi_hand_landmarks:
                # Get image dimensions
                height, width, _ = image.shape
                hand_coords = {}

                # Iterate through each landmark in the hand
                for idx, landmark in enumerate(hand_landmarks.landmark):
                    x, y, z = landmark.x, landmark.y, landmark.z  # Normalized coordinates
                    pixel_x, pixel_y, pixle_z = int(round(x * width)), int(round(y * height)), int(round(z * 100))  # Convert to pixel values
                    hand_coords[idx] = (pixel_x, pixel_y, pixle_z)

                    cv2.circle(image, (pixel_x, pixel_y), 5, (0, 255, 255), -1)  # Yellow dot

                print("Hand Landmarks:")
                for idx, coord in hand_coords.items():
                    print(f"Landmark {idx}: x={round(coord[0])}, y={round(coord[1])}, z={round(coord[2]):.2f}")

                mp_drawing.draw_landmarks(
                    image,
                    hand_landmarks,
                    mp_hands.HAND_CONNECTIONS)

        cv2.imshow('Pose and Hand Detection', image)

        if cv2.waitKey(5) & 0xFF == 27:
            break

cap.release()
cv2.destroyAllWindows()
