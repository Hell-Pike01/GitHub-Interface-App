import subprocess
import sys
import os

def forge_payload():
    target_script = "STANDALONE_GIT_HANDLER.py"
    
    if not os.path.exists(target_script):
        print(f"CRITICAL ERROR: Target asset '{target_script}' not found in the current sector.")
        print("Abort. Place this build script in the exact same directory as the handler.")
        input("\nPress ENTER to close this terminal...")
        sys.exit(1)

    print("Initiating PyInstaller compilation matrix...")
    print("Target acquired. Forging standalone executable...")
    
    # Tactical parameters: 
    # --noconfirm: Overwrite existing builds without pausing for input.
    # --onefile: Compress all dependencies into a single payload.
    # --windowed: Suppress the background terminal on execution.
    command = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm",
        "--onefile",
        "--windowed",
        target_script
    ]
    
    try:
        subprocess.run(command, check=True)
        print("\n" + "="*50)
        print("MISSION ACCOMPLISHED.")
        print("Payload forged successfully. The executable is secured in the 'dist' directory.")
        print("="*50)
    except subprocess.CalledProcessError as e:
        print(f"\nCRITICAL ERROR: Compilation failed. PyInstaller returned exit code: {e.returncode}")
    except FileNotFoundError:
        print("\nCRITICAL ERROR: PyInstaller is not installed or not registered in the system PATH.")
        print("Execute 'pip install pyinstaller' in your terminal before running this protocol.")
    except Exception as e:
        print(f"\nCRITICAL ERROR: Unforeseen system failure: {str(e)}")

    # Tactical hold to prevent the terminal from vanishing
    input("\nPress ENTER to close this terminal...")

if __name__ == "__main__":
    forge_payload()