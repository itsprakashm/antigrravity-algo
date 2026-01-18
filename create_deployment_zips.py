import os
import zipfile
import fnmatch

def create_zip(source_dir, output_filename, ignore_patterns):
    """
    Creates a zip file from a source directory, excluding files matching ignore_patterns.
    """
    with zipfile.ZipFile(output_filename, 'w', zipfile.ZIP_DEFLATED) as zipf:
        for root, dirs, files in os.walk(source_dir):
            # Modify dirs in-place to skip ignored directories
            dirs[:] = [d for d in dirs if not any(fnmatch.fnmatch(d, pattern) for pattern in ignore_patterns)]
            
            for file in files:
                file_path = os.path.join(root, file)
                relative_path = os.path.relpath(file_path, os.path.dirname(source_dir)) # Zip structure starts from parent of source_dir
                
                # Check if file matches any ignore pattern
                if any(fnmatch.fnmatch(file, pattern) for pattern in ignore_patterns):
                    continue
                
                # Additional specific checks for "test scripts"
                if file.startswith('test_') or file.endswith('_test.py') or file.endswith('.test.js') or file.endswith('.spec.js'):
                    continue

                print(f"Adding {relative_path}")
                zipf.write(file_path, relative_path)

def main():
    root_dir = os.getcwd()
    
    # Define ignore patterns
    # Note: excluding node_modules and venv/git is standard for "only application related file"
    ignore_patterns = [
        '*.md', 
        '*.env', 
        '*.db', 
        '*.sqlite', 
        '*.sqlite3', 
        '__pycache__', 
        'node_modules', 
        '.git', 
        '.venv', 
        'venv', 
        '*.pyc', 
        '.DS_Store',
        '*.log',
        '*.ps1',
        '*.bat',
        'instance', # Often contains db files in Flask
        'logs',
        '.vscode',
        '.idea',
        'coverage',
        'dist',
        'build',
        # Exclude specific utility/test patterns
        'test_*', '*_test.py',
        'verify_*', 
        'check_*',
        'setup_*',
        'create_tables.py',
        'debug_output*.txt',
        '*.txt', # Exclude text reports
        'angel_tokens.json', # Exclude sensitive tokens
    ]
    
    # Allow requirements.txt
    allow_patterns = ['requirements.txt']

    # Create Backend Zip
    if os.path.exists('backend'):
        print("Creating backend.zip...")
        with zipfile.ZipFile('backend.zip', 'w', zipfile.ZIP_DEFLATED) as zipf:
            for root, dirs, files in os.walk('backend'):
                # Modify dirs in-place to skip ignored directories
                dirs[:] = [d for d in dirs if not any(fnmatch.fnmatch(d, pattern) for pattern in ignore_patterns)]
                
                for file in files:
                    file_path = os.path.join(root, file)
                    relative_path = os.path.relpath(file_path, os.path.dirname('backend')) # 'backend/...'
                    
                    # Check if file matches any ignore pattern
                    should_ignore = False
                    if any(fnmatch.fnmatch(file, pattern) for pattern in ignore_patterns):
                        should_ignore = True
                    
                    # Exception for allow_patterns (like requirements.txt)
                    if any(fnmatch.fnmatch(file, pattern) for pattern in allow_patterns):
                        should_ignore = False
                        
                    # Specific exclude for debug scripts that are likely not modules
                    if file.startswith('debug_') and file != 'api_debug_logger.py':
                         should_ignore = True
                    
                    if file.startswith('close_stale_'):
                        should_ignore = True

                    if not should_ignore:
                        print(f"Adding {relative_path}")
                        zipf.write(file_path, relative_path)
    else:
        print("backend directory not found.")

    # Create Frontend Zip
    if os.path.exists('frontend'):
        print("Creating frontend.zip...")
        create_zip('frontend', 'frontend.zip', ignore_patterns)
    else:
        print("frontend directory not found.")
        
    print("Done.")

if __name__ == "__main__":
    main()
