import subprocess
import sys

def get_first_youtube_url_via_ytdlp(query):
    """
    Uses the external yt-dlp tool to search YouTube and extract the standard URL (webpage_url).
    """
    search_term = f"ytsearch1:{query}" # ytsearch1: limits to the first result
    
    # NEW COMMAND: Use --print "webpage_url" to get the standard watch link.
    command = ['yt-dlp', '--print', 'webpage_url', '--skip-download', search_term]
    
    print(f"DEBUG: Executing command: {' '.join(command)}")

    try:
        # Run the command and capture the output
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            check=True,  # Raise an exception for non-zero exit codes
            timeout=15   # Set a timeout for safety
        )
        
        # The URL is the first line of the standard output
        url = result.stdout.strip().split('\n')[0]
        
        if url.startswith("http"):
            print(f"SUCCESS: Found URL: {url}")
            return url
        else:
            print("FAILURE: yt-dlp ran but returned an invalid URL.")
            print(f"DEBUG: Raw yt-dlp output: {result.stdout.strip()}")
            return None

    except subprocess.CalledProcessError as e:
        print("CRITICAL ERROR: yt-dlp failed (Search error/Block).")
        print(f"ERROR OUTPUT: {e.stderr.strip()}")
        return None
    except Exception as e:
        print(f"UNEXPECTED ERROR: {e}")
        return None

# --- TEST EXECUTION (Ensure your test script is updated with the new command) ---
test_query = "Recipie for egg porota in english"

print("--- Running yt-dlp Search Test ---")
final_url = get_first_youtube_url_via_ytdlp(test_query)

if final_url:
    print(f"\nFINAL RESULT: {final_url} ")
else:
    print("\nFINAL RESULT: Failed to get URL.")