# Accounting Print and Archive

A simple desktop tool for processing PDF invoices in accounting workflows. Go through your invoices line by line, print each one, and automatically move it to your archive folder.

## Features

- **Print & Archive**: Print PDFs and automatically move them to archive folder
- **File Preview**: Open files to inspect before processing
- **Search & Filter**: Find specific invoices quickly
- **Simple Interface**: Clean, focused workflow for accounting tasks

## Setup

### Quick Start
1. Download the exe from [Releases](https://github.com/ptmrio/accounting-print-and-archive/releases)
2. Copy `config.yaml.example` to `config.yaml` and edit folder paths
3. Run the application

### Development Setup
```bash
# Create virtual environment
python -m venv venv

# Activate (Windows)
venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Run
python accounting-print-and-archive.py
```

## Configuration

Edit `config.yaml`:
```yaml
source_folder: './invoices-todo'    # Folder with invoices to process
target_folder: './invoices-archive' # Where processed files go
```

## Workflow

1. Place PDF invoices in your source folder
2. Launch the application
3. For each invoice:
   - Click "Open" to preview if needed
   - Click "Print & Archive" to process
4. File gets printed and moved to archive automatically

## License

MIT License