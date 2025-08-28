import os
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from werkzeug.utils import secure_filename
import ebooklib
from ebooklib import epub
from bs4 import BeautifulSoup
import time
import traceback

app = Flask(__name__)
CORS(app)

UPLOAD_FOLDER = 'uploads'
TRANSLATED_FOLDER = 'translated'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['TRANSLATED_FOLDER'] = TRANSLATED_FOLDER
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(TRANSLATED_FOLDER, exist_ok=True)

def dummy_translate_text(text, target_language):
    return f"[{target_language}] {text}"

@app.route('/upload', methods=['POST'])
def upload_file():
    if 'file' not in request.files:
        return jsonify({'error': 'No file part'}), 400
    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No selected file'}), 400
    
    if file and file.filename.endswith('.epub'):
        timestamp = str(int(time.time()))
        original_filename = secure_filename(file.filename)
        unique_filename = f"{timestamp}_{original_filename}"
        
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)
        file.save(filepath)

        target_language = request.form.get('target_language', 'id')

        translated_filename = f"translated_{unique_filename}"
        translated_filepath = os.path.join(app.config['TRANSLATED_FOLDER'], translated_filename)

        try:
            book = epub.read_epub(filepath)
            new_book = epub.EpubBook()

            for namespace, data in book.metadata.items():
                for name, value_list in data.items():
                    for value, attrs in value_list:
                        new_book.add_metadata(namespace, name, value, attrs)

            # --- BAGIAN YANG DIPERBAIKI ---
            # Mengambil judul asli dengan cara yang benar
            original_title = "Untitled" # Judul default jika tidak ditemukan
            title_metadata = book.get_metadata('DC', 'title')
            if title_metadata:
                original_title = title_metadata[0][0]
            
            # Mengatur judul baru dan bahasa
            new_book.set_title(f"Translated: {original_title}")
            new_book.set_language(target_language)

            # Proses dan tambahkan item
            for item in book.get_items():
                if item.get_type() == ebooklib.ITEM_DOCUMENT:
                    soup = BeautifulSoup(item.get_content(), 'html.parser')
                    for tag in soup.find_all(string=True):
                        if tag.parent.name not in ['style', 'script', 'head', 'title'] and tag.string.strip():
                            translated_text = dummy_translate_text(tag.string, target_language)
                            tag.string.replace_with(translated_text)
                    item.set_content(str(soup).encode('utf-8'))
                
                new_book.add_item(item)

            new_book.toc = book.toc
            new_book.spine = book.spine
            new_book.guide = book.guide

            epub.write_epub(translated_filepath, new_book, {})
            return jsonify({'translated_file': translated_filename})

        except Exception as e:
            print(f"=====================================")
            print(f"ERROR PROCESSING EPUB: {e}")
            traceback.print_exc()
            print(f"=====================================")
            return jsonify({'error': 'Failed to process ePub file'}), 500
    
    return jsonify({'error': 'Invalid file type, please upload an .epub file'}), 400

@app.route('/view/<filename>')
def view_file(filename):
    return send_from_directory(app.config['TRANSLATED_FOLDER'], filename)

if __name__ == '__main__':
    app.run(debug=True)