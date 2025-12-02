#!/usr/bin/env python3
"""
Integration test for CPU Bridge → Qwen GPU Server

This script:
1. Uploads test images from qwen_production/input to MinIO
2. Creates a job via CPU Bridge API
3. Monitors job status
4. Verifies job reaches Qwen server
"""

import os
import sys
import time
import json
import requests
from pathlib import Path
from minio import Minio
from minio.error import S3Error

# Configuration
BRIDGE_URL = os.getenv("BRIDGE_URL", "http://localhost:8080")
GATEWAY_SECRET = os.getenv("GATEWAY_TO_BRIDGE_SECRET", "test-gateway-secret")
QWEN_SERVER_URL = os.getenv("QWEN_SERVER_URL", "http://99.27.206.243:54928")
BRIDGE_TO_GPU_SECRET = os.getenv("BRIDGE_TO_GPU_SECRET", "TEST_BRIDGE_TO_GPU_SECRET")

# MinIO configuration
MINIO_ENDPOINT = os.getenv("MINIO_ENDPOINT", "localhost:9000")
MINIO_ACCESS_KEY = os.getenv("MINIO_ACCESS_KEY", "minioadmin")
MINIO_SECRET_KEY = os.getenv("MINIO_SECRET_KEY", "minioadmin")
MINIO_BUCKET = os.getenv("MINIO_BUCKET", "vton-inputs-private")
MINIO_SECURE = os.getenv("MINIO_SECURE", "false").lower() == "true"

# Test image paths
QWEN_INPUT_DIR = Path("/home/fashionx/qwen_production/vtryon2/input")
TEST_USER_ID = "test-user-qwen"
TEST_SESSION_ID = "test-session-qwen"


def setup_minio_client():
    """Initialize MinIO client"""
    return Minio(
        endpoint=MINIO_ENDPOINT,
        access_key=MINIO_ACCESS_KEY,
        secret_key=MINIO_SECRET_KEY,
        secure=MINIO_SECURE
    )


def upload_test_images(minio_client):
    """Upload test images from qwen_production/input to MinIO"""
    print("\n=== Uploading Test Images to MinIO ===")
    
    # Check if input directory exists
    if not QWEN_INPUT_DIR.exists():
        print(f"ERROR: Input directory not found: {QWEN_INPUT_DIR}")
        print("Please ensure the Qwen server input directory exists with test images")
        return None, None
    
    # Find images
    masked_person_path = QWEN_INPUT_DIR / "masked_person.png"
    garment_path = QWEN_INPUT_DIR / "cloth.png"
    
    if not masked_person_path.exists():
        print(f"ERROR: masked_person.png not found in {QWEN_INPUT_DIR}")
        return None, None
    
    if not garment_path.exists():
        print(f"ERROR: cloth.png not found in {QWEN_INPUT_DIR}")
        return None, None
    
    # Create storage keys
    storage_keys = {
        "masked_user_image": f"vton-inputs-private/{TEST_USER_ID}/{TEST_SESSION_ID}/masked_person.png",
        "garment_image": f"vton-inputs-private/{TEST_USER_ID}/{TEST_SESSION_ID}/cloth.png"
    }
    
    try:
        # Upload masked_person.png
        print(f"Uploading {masked_person_path.name}...")
        minio_client.fput_object(
            bucket_name=MINIO_BUCKET,
            object_name=storage_keys["masked_user_image"],
            file_path=str(masked_person_path)
        )
        print(f"✓ Uploaded: {storage_keys['masked_user_image']}")
        
        # Upload cloth.png
        print(f"Uploading {garment_path.name}...")
        minio_client.fput_object(
            bucket_name=MINIO_BUCKET,
            object_name=storage_keys["garment_image"],
            file_path=str(garment_path)
        )
        print(f"✓ Uploaded: {storage_keys['garment_image']}")
        
        return storage_keys, True
        
    except S3Error as e:
        print(f"ERROR: Failed to upload images: {e}")
        return None, False


def create_job(storage_keys):
    """Create a job via CPU Bridge API"""
    print("\n=== Creating Job via CPU Bridge ===")
    
    url = f"{BRIDGE_URL}/bridge/tryon"
    headers = {
        "Content-Type": "application/json",
        "X-Internal-Auth": GATEWAY_SECRET
    }
    
    payload = {
        "user_id": TEST_USER_ID,
        "session_id": TEST_SESSION_ID,
        "provider": "qwen",
        "storage_keys": storage_keys,
        "config": {
            "seed": 42,
            "steps": 4,
            "cfg": 1.0,
            "prompt": "将图片 1 中的绿色遮罩区域仅用于判断服装属于上半身或下半身，不要将服装限制在遮罩范围内。\n\n将图片 2 中的服装自然地穿戴到图片 1 中的人物身上，保持图片 2 中服装的完整形状、袖长和轮廓。无论图片 2 是单独的服装图还是人物穿着该服装的图，都应准确地转移服装，同时保留其原始面料质感、材质细节和颜色准确性。\n\n确保图片 1 中人物的面部、头发和皮肤完全保持不变。光照与阴影应自然匹配图片 1 的环境，但服装的材质外观必须忠实于图片 2。\n\n保持边缘平滑融合、阴影逼真，整体效果自然且不改变人物的身份特征"
        }
    }
    
    try:
        response = requests.post(url, json=payload, headers=headers, timeout=10)
        response.raise_for_status()
        
        result = response.json()
        job_id = result.get("job_id")
        status = result.get("status")
        
        print(f"✓ Job created successfully")
        print(f"  Job ID: {job_id}")
        print(f"  Status: {status}")
        
        return job_id
        
    except requests.exceptions.RequestException as e:
        print(f"ERROR: Failed to create job: {e}")
        if hasattr(e, 'response') and e.response is not None:
            print(f"  Response: {e.response.text}")
        return None


def check_job_status(job_id):
    """Check job status from CPU Bridge"""
    url = f"{BRIDGE_URL}/bridge/tryon/{job_id}"
    headers = {
        "X-Internal-Auth": GATEWAY_SECRET
    }
    
    try:
        response = requests.get(url, headers=headers, timeout=5)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        print(f"ERROR: Failed to get job status: {e}")
        return None


def check_qwen_server_status():
    """Check if Qwen server is reachable"""
    print("\n=== Checking Qwen Server Status ===")
    
    # Try health endpoint (if available)
    try:
        health_url = f"{QWEN_SERVER_URL}/health"
        response = requests.get(health_url, timeout=5)
        if response.status_code == 200:
            print(f"✓ Qwen server is reachable at {QWEN_SERVER_URL}")
            health_data = response.json()
            if "node_id" in health_data:
                print(f"  Node ID: {health_data.get('node_id')}")
            return True
    except requests.exceptions.ConnectionError:
        print(f"✗ Qwen server is NOT reachable at {QWEN_SERVER_URL}")
        print("  Please start the Qwen GPU server first")
        return False
    except Exception as e:
        # Health endpoint might not exist, try status endpoint
        pass
    
    # Try status endpoint (will need auth, but confirms server is up)
    try:
        status_url = f"{QWEN_SERVER_URL}/gpu/status"
        # This will likely return 401, but that confirms server is up
        response = requests.get(status_url, timeout=5)
        if response.status_code == 200:
            print(f"✓ Qwen server is reachable at {QWEN_SERVER_URL}")
            status_data = response.json()
            if "node_id" in status_data:
                print(f"  Node ID: {status_data.get('node_id')}")
                print(f"  Busy: {status_data.get('busy', 'unknown')}")
            return True
        elif response.status_code == 401:
            print(f"✓ Qwen server is reachable at {QWEN_SERVER_URL} (auth required)")
            return True
    except requests.exceptions.ConnectionError:
        print(f"✗ Qwen server is NOT reachable at {QWEN_SERVER_URL}")
        print("  Please start the Qwen GPU server first")
        return False
    except Exception as e:
        print(f"⚠ Qwen server check error: {e}")
        print(f"  Assuming server is up at {QWEN_SERVER_URL}")
        return True  # Assume it's up if we get a different error
    
    return False


def monitor_job(job_id, max_wait=120):
    """Monitor job status until completion or timeout"""
    print(f"\n=== Monitoring Job {job_id} ===")
    print("Waiting for job to be dispatched to Qwen server...")
    
    start_time = time.time()
    last_status = None
    
    while time.time() - start_time < max_wait:
        job_status = check_job_status(job_id)
        
        if not job_status:
            time.sleep(2)
            continue
        
        current_status = job_status.get("status")
        gpu_node_id = job_status.get("gpu_node_id")
        
        # Print status if it changed
        if current_status != last_status:
            print(f"\n[{int(time.time() - start_time)}s] Status: {current_status}", end="")
            if gpu_node_id:
                print(f" → GPU: {gpu_node_id}", end="")
            print()
            last_status = current_status
        
        # Check if job reached GPU server
        if current_status == "RUNNING" and gpu_node_id:
            print(f"\n✓ SUCCESS: Job reached Qwen server!")
            print(f"  GPU Node: {gpu_node_id}")
            print(f"  Status: {current_status}")
            return True
        
        # Check if job completed (we don't care about this for this test)
        if current_status in ["SUCCESS", "FAILED", "TIMEOUT"]:
            print(f"\nJob completed with status: {current_status}")
            if gpu_node_id:
                print(f"✓ Job was dispatched to GPU: {gpu_node_id}")
                return True
            return False
        
        time.sleep(2)
    
    print(f"\n⚠ Timeout after {max_wait} seconds")
    final_status = check_job_status(job_id)
    if final_status:
        print(f"Final status: {final_status.get('status')}")
        if final_status.get("gpu_node_id"):
            print(f"✓ Job was dispatched to GPU: {final_status.get('gpu_node_id')}")
            return True
    
    return False


def main():
    """Main test execution"""
    print("=" * 60)
    print("CPU Bridge → Qwen GPU Server Integration Test")
    print("=" * 60)
    
    # Step 1: Check Qwen server
    if not check_qwen_server_status():
        print("\n❌ TEST FAILED: Qwen server is not reachable")
        print("Please start the Qwen GPU server and try again")
        sys.exit(1)
    
    # Step 2: Setup MinIO and upload images
    minio_client = setup_minio_client()
    storage_keys, upload_success = upload_test_images(minio_client)
    
    if not upload_success:
        print("\n❌ TEST FAILED: Could not upload test images")
        sys.exit(1)
    
    # Step 3: Create job
    job_id = create_job(storage_keys)
    if not job_id:
        print("\n❌ TEST FAILED: Could not create job")
        sys.exit(1)
    
    # Step 4: Monitor job
    success = monitor_job(job_id, max_wait=120)
    
    # Final result
    print("\n" + "=" * 60)
    if success:
        print("✅ TEST PASSED: Job successfully reached Qwen server!")
    else:
        print("❌ TEST FAILED: Job did not reach Qwen server")
    print("=" * 60)
    
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()

