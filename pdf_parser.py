import pdfplumber
import re
from datetime import datetime
import dateutil.parser

# The target keywords to look for in the "អ្នកចូលរួម" (Participants) column
TARGET_KEYWORDS = [
    "ការិ.សវន២",
    "ការ.សវន២",
    "ការ.សវនកម២",
    "លោក-លោកស្រីប្រធានការិយាល័យ",
    "ប្រធានការិយាល័យ",
    "លោក-លោកស្រីអនុប្រធានការិយាល័យ",
    "អនុប្រធានការិយាល័យ",
    "ប្រធានការិយាល័យទាំងអស់",
    "គ្រប់ការិយាល័យទាំងអស់"
]

def clean_khmer_text(text):
    if not text:
        return ""
    text = text.replace('\x00', '')
    text = text.replace('\u200b', '')
    return text.strip()

def normalize_text_for_match(text):
    if not text: 
        return ""
    # Remove all whitespace, newlines, and common punctuation for a bulletproof substring match
    return re.sub(r'[\s\u200b\x00\-\.,]', '', text)

def contains_target(text):
    if not text:
        return False
    
    # Normalize text to remove hidden spaces, newlines, or punctuation inside words
    norm_text = normalize_text_for_match(text)
    
    for kw in TARGET_KEYWORDS:
        norm_kw = normalize_text_for_match(kw)
        if norm_kw in norm_text:
            return True
    return False

def parse_date_string(date_str):
    if not date_str:
        return "Unknown Date", "Unknown Time"
    try:
        clean_date = date_str.replace(' at ', ' ')
        dt = dateutil.parser.parse(clean_date)
        return dt.strftime("%Y-%m-%d"), dt.strftime("%H:%M")
    except Exception as e:
        print(f"Failed to parse date: {date_str} - {e}")
        # Fallback to the raw text so we never skip a valid meeting!
        return date_str.strip(), "N/A"

def process_pdf(file_path):
    matches = []
    try:
        with pdfplumber.open(file_path) as pdf:
            for page in pdf.pages:
                tables = page.extract_tables()
                for table in tables:
                    for row in table:
                        # Be more lenient with columns (some PDFs merge the notes column)
                        if row and len(row) >= 5:
                            date_time_col = clean_khmer_text(row[0])
                            subject_col = clean_khmer_text(row[1])
                            chairman_col = clean_khmer_text(row[2])
                            participants_col = clean_khmer_text(row[3])
                            location_col = clean_khmer_text(row[4])
                            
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
