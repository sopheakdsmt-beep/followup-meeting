import pdfplumber
import re
from datetime import datetime
import dateutil.parser

# The target keywords to look for in the "អ្នកចូលរួម" (Participants) column
TARGET_KEYWORDS = [
    "ការិ.សវន២",
    "ការ.សវន២",  # Alternative OCR extraction without vowel
    "ការ.សវនកម២", # Alternative OCR extraction seen in sample
    "លោក-លោកស្រីប្រធានការិយាល័យ",
    "ប្រធានការិយាល័យ", # Broadened slightly for OCR robustness
    "លោក-លោកស្រីអនុប្រធានការិយាល័យ",
    "អនុប្រធានការិយាល័យ",
    "ប្រធានការិយាល័យទាំងអស់",
    "គ្រប់ការិយាល័យទាំងអស់"
]

def clean_khmer_text(text):
    if not text:
        return ""
    # Remove zero-width characters and extra spaces often found in PDF OCR
    text = text.replace('\x00', '')
    text = text.replace('\u200b', '')
    return text.strip()

def contains_target(text):
    if not text:
        return False
    text = clean_khmer_text(text)
    
    for kw in TARGET_KEYWORDS:
        if kw in text:
            return True
    return False

def parse_date_string(date_str):
    """
    Parses 'Tuesday, 23 June 2026 at 03:00' 
    Returns ('2026-06-23', '03:00')
    """
    try:
        # Remove 'at' to make it easier for dateutil
        clean_date = date_str.replace(' at ', ' ')
        dt = dateutil.parser.parse(clean_date)
        return dt.strftime("%Y-%m-%d"), dt.strftime("%H:%M")
    except Exception as e:
        print(f"Failed to parse date: {date_str} - {e}")
        return None, None

def process_pdf(file_path):
    """
    Reads the PDF, looks for meetings with target participants,
    and returns a list of dictionaries with meeting details.
    """
    matches = []
    try:
        with pdfplumber.open(file_path) as pdf:
            for page in pdf.pages:
                tables = page.extract_tables()
                for table in tables:
                    for row in table:
                        if len(row) >= 6:
                            date_time_col = clean_khmer_text(row[0])
                            subject_col = clean_khmer_text(row[1])
                            chairman_col = clean_khmer_text(row[2])
                            participants_col = clean_khmer_text(row[3])
                            location_col = clean_khmer_text(row[4])
                            
                            # Skip header rows or empty rows
                            if not date_time_col or "Date" in date_time_col:
                                continue
                                
                            if contains_target(participants_col):
                                date_val, time_val = parse_date_string(date_time_col)
                                if date_val:
                                    matches.append({
                                        'date': date_val,
                                        'time': time_val,
                                        'subject': subject_col,
                                        'chairman': chairman_col,
                                        'participants': participants_col,
                                        'location': location_col
                                    })
    except Exception as e:
        print(f"Error processing PDF {file_path}: {e}")
        
    return matches
