import os
import boto3
from botocore.exceptions import NoCredentialsError, PartialCredentialsError
from PIL import Image, ImageDraw, ImageFont
import requests
from io import BytesIO

from PIL import Image, ImageDraw, ImageFont

def generate_placeholder_image(output_path, text="Placeholder Image", size=(150, 150), color=(200, 200, 200)):
    """
    Generates a placeholder image using Pillow and saves it to the specified output path.
    """
    img = Image.new("RGB", size, color)  # 배경 색상으로 이미지 생성
    draw = ImageDraw.Draw(img)

    # 텍스트 추가
    try:
        font = ImageFont.load_default()  # 기본 폰트 로드
        # 텍스트의 크기 계산: textbbox는 텍스트 경계 상자를 반환
        text_bbox = draw.textbbox((0, 0), text, font=font)
        text_width = text_bbox[2] - text_bbox[0]  # 텍스트의 너비
        text_height = text_bbox[3] - text_bbox[1]  # 텍스트의 높이
        text_position = ((size[0] - text_width) // 2, (size[1] - text_height) // 2)  # 중앙 정렬
        draw.text(text_position, text, fill="black", font=font)  # 이미지에 텍스트 그리기
    except IOError:
        print("[WARNING] Could not load custom font. Using default settings.")

    img.save(output_path)
    print(f"[INFO] Placeholder image generated at {output_path}")

def upload_to_s3(file_path, bucket_name, object_key):
    """
    Uploads a file to S3.
    """
    s3 = boto3.client('s3')
    try:
        s3.upload_file(file_path, bucket_name, object_key)
        print(f"[INFO] Uploaded {file_path} to S3: Bucket={bucket_name}, Object={object_key}")
    except NoCredentialsError:
        print("[ERROR] AWS credentials not configured properly.")
    except PartialCredentialsError:
        print("[ERROR] Incomplete AWS credentials configuration.")

def upload_image_to_s3(source_url, bucket_name, object_key):
    """
    Downloads an image from a URL (or generates a placeholder if the URL fails),
    then uploads it to an S3 bucket.
    """
    image_path = "/tmp/placeholder.png"  # Temporary local path for the generated image

    try:
        # Attempt to download the image
        response = requests.get(source_url, timeout=10)
        response.raise_for_status()  # Raises an error for bad responses (4xx or 5xx)
        img = Image.open(BytesIO(response.content))
        img.save(image_path)
        print(f"[INFO] Image downloaded and saved at {image_path}")
    except (requests.exceptions.RequestException, IOError) as e:
        print(f"[WARNING] Failed to download the image from {source_url}. Error: {e}")
        # Fallback to generating a placeholder image
        generate_placeholder_image(image_path)

    # Upload the image to S3
    upload_to_s3(image_path, bucket_name, object_key)

def main():
    """
    Main function to manage the workflow.
    """
    # Configuration
    bucket_name = os.getenv("S3_BUCKET_NAME")
    object_key = "featured_images/20260108080502.png"  # Example key
    placeholder_url = "https://via.placeholder.com/150"

    # Ensure required environment variables are set
    if not bucket_name:
        print("[ERROR] S3 bucket name is not configured. Exiting.")
        return

    # Upload image to S3 with fallback logic
    upload_image_to_s3(placeholder_url, bucket_name, object_key)

if __name__ == "__main__":
    main()
