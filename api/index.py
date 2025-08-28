from flask import Flask, request, send_file
from flask_cors import CORS
import ebooklib
from ebooklib import epub
from bs4 import BeautifulSoup
import io # Diperlukan untuk memproses file di memori

# Ubah 'app' menjadi 'api' agar Vercel bisa mengidentifikasinya
api = Flask(__name__)
CORS(api)

def dummy_translate_text(text, target_language):
    return f"[{target_language}] {text}"

# Semua logika sekarang berada di rute root ('/') dari fungsi ini
@api.route('/', methods=['POST'])
def translate_epub():
    if 'file' not in request.files:
        return 'No file part', 400
    
    file = request.files['file']
    if file.filename == '' or not file.filename.endswith('.epub'):
        return 'Invalid file', 400

    target_language = request.form.get('target_language', 'id')

    try:
        # Baca file ePub langsung dari stream memori
        original_file_stream = io.BytesIO(file.read())
        book = epub.read_epub(original_file_stream)
        new_book = epub.EpubBook()

        # Salin metadata
        for namespace, data in book.metadata.items():
            for name, value_list in data.items():
                for value, attrs in value_list:
                    new_book.add_metadata(namespace, name, value, attrs)

        original_title = "Untitled"
        title_metadata = book.get_metadata('DC', 'title')
        if title_metadata:
            original_title = title_metadata[0][0]
        
        new_book.set_title(f"Translated: {original_title}")
        new_book.set_language(target_language)

        # Proses item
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

        # Simpan ePub yang sudah jadi ke stream memori
        translated_file_stream = io.BytesIO()
        epub.write_epub(translated_file_stream, new_book, {})
        translated_file_stream.seek(0) # Kembali ke awal stream

        # Kirim file langsung sebagai respons
        return send_file(
            translated_file_stream,
            as_attachment=True,
            download_name=f"translated_{file.filename}",
            mimetype='application/epub+zip'
        )

    except Exception as e:
        print(f"ERROR: {e}")
        return str(e), 500