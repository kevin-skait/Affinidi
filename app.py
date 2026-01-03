import os
from flask import Flask, render_template, request, redirect, url_for, send_from_directory, flash
from flask_sqlalchemy import SQLAlchemy
from werkzeug.utils import secure_filename
from mutagen.mp3 import MP3
from mutagen.wave import WAVE
from mutagen.oggvorbis import OggVorbis

app = Flask(__name__)
app.config['SECRET_KEY'] = 'a_secure_secret_key'  # Needed for flashing messages
app.config['UPLOAD_FOLDER'] = 'uploads'
# Use instance folder for the database
db_path = os.path.join(app.instance_path, 'music.db')
app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{db_path}'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

class Song(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    artist = db.Column(db.String(100))
    album = db.Column(db.String(100))
    filepath = db.Column(db.String(200), nullable=False, unique=True)

def _extract_metadata(filepath):
    """Extracts metadata from an audio file."""
    filename = os.path.basename(filepath)
    title = os.path.splitext(filename)[0]
    artist = "Unknown Artist"
    album = "Unknown Album"

    try:
        if filename.lower().endswith('.mp3'):
            audio = MP3(filepath)
            if 'TIT2' in audio: title = audio['TIT2'].text[0]
            if 'TPE1' in audio: artist = audio['TPE1'].text[0]
            if 'TALB' in audio: album = audio['TALB'].text[0]
        elif filename.lower().endswith('.wav'):
            audio = WAVE(filepath)
            # WAVE metadata support in mutagen is limited, this is a placeholder
            pass
        elif filename.lower().endswith('.ogg'):
            audio = OggVorbis(filepath)
            if 'title' in audio: title = audio['title'][0]
            if 'artist' in audio: artist = audio['artist'][0]
            if 'album' in audio: album = audio['album'][0]
    except Exception as e:
        print(f"Could not extract metadata from {filename}: {e}")

    return str(title), str(artist), str(album)

@app.before_request
def setup_app():
    # Create instance folder if it doesn't exist
    if not os.path.exists(app.instance_path):
        os.makedirs(app.instance_path)
    # Create uploads folder if it doesn't exist
    if not os.path.exists(app.config['UPLOAD_FOLDER']):
        os.makedirs(app.config['UPLOAD_FOLDER'])
    # Create database tables if they don't exist
    db.create_all()

@app.route('/')
def library():
    songs = Song.query.all()
    return render_template('library.html', songs=songs)

@app.route('/upload', methods=['GET', 'POST'])
def upload():
    if request.method == 'POST':
        if 'file' not in request.files:
            flash('No file part')
            return redirect(request.url)
        file = request.files['file']
        if file.filename == '':
            flash('No selected file')
            return redirect(request.url)
        if file:
            filename = secure_filename(file.filename)
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)

            # Use filepath relative to instance for DB consistency
            db_filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            if Song.query.filter_by(filepath=db_filepath).first():
                flash('File already exists. Please choose a different name.')
                return redirect(request.url)

            file.save(filepath)
            title, artist, album = _extract_metadata(filepath)

            new_song = Song(title=title, artist=artist, album=album, filepath=db_filepath)
            db.session.add(new_song)
            db.session.commit()
            flash(f'Song "{title}" uploaded successfully!')
            return redirect(url_for('library'))
    return render_template('upload.html')

@app.route('/uploads/<path:filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

if __name__ == '__main__':
    with app.app_context():
        setup_app()
    app.run(debug=True)
