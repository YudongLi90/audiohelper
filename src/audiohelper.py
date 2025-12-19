import codecs
import os
import re   
from chardet import detect
import logging
from pathlib import Path
import subprocess
import shutil

from chardet.universaldetector import UniversalDetector


# get file encoding type
def get_encoding_type(file):
    """detect the encoding type of a file using package chardet

    Args:
        file (String): File name with absolute path.

    Returns:
        String: encoding type
    """
    with open(file, 'rb') as f:
        rawdata = f.read()
    return detect(rawdata)['encoding']

def move_file(srcfile,dest_dir):
    src_filename = os.path.basename(srcfile)
    src_name = os.path.splitext(src_filename)[0]
    src_ext = os.path.splitext(src_filename)[1]
    #dest_dir = os.path.join(srcdir,'backup')
    Path(dest_dir).mkdir(parents=True, exist_ok=True)
    
    move_finished = False
    move_counter = 0
    while not move_finished:
        # try original name at first, add (counter) for next tries
        if move_counter == 0:
            dest_file = os.path.join(dest_dir,src_filename)
        else:
            logging.log("File already exist! Default behavior to write another copy!")
            dest_file = os.path.join(dest_dir,src_name) + "-" + str(move_counter)+ src_ext
        # if file exists, increment counter and try again
        if os.path.isfile(dest_file):
            move_counter += 1
            continue
        # else, move the file (with or without counter) to the new destination
        shutil.move(srcfile, dest_file)
        # quit while loop
        move_finished = True
    return move_finished

def flexible_convert(srcfile,encoding_lst):
    success = 0
    for encodingtype in encoding_lst:
        try:
            convert2utf8(srcfile,encodingtype)
        except UnicodeDecodeError:
            print("Encoding type: " + encodingtype + " did not work!")
            success = 0
        except UnicodeEncodeError:
            print('Encode Error')
            success = 0
        else:
            success = 1
            print(encodingtype + " worked!")
            return success
    return success

def convert2utf8(srcfile,source_encoding):
    """convert file to utf-8 encoding format

    Args:
        srcfile (string): source file name, absolute path
        source_encoding (string): encoding type of the source file. "GB2312" "GBK" ..
    """
    src_filename = os.path.basename(srcfile)
    src_name = os.path.splitext(os.path.basename(srcfile)) [0]
    src_ext = os.path.splitext(os.path.basename(srcfile)) [1]
    srcdir = os.path.dirname(srcfile)
    dest_dir = os.path.join(srcdir,'backup')
    Path(dest_dir).mkdir(parents=True, exist_ok=True)
    trgfile = os.path.join(dest_dir,'utf-8.cue')
    proceed = 1
    bad_words = ['ISRC']
    try: 
        with codecs.open(srcfile, 'r', encoding=source_encoding) as f, codecs.open(trgfile, 'w', encoding='utf-8') as e:
            # text = f.read() # for small files, for big use chunks
            # e.write(text)
            for line in f:
                if not any(bad_word in line for bad_word in bad_words):
                    e.write(line)
    except UnicodeDecodeError as e:
        print('Decode Error: ' + srcfile)
        proceed = 0
        raise e
    except UnicodeEncodeError as e:
        print('Encode Error')
        proceed = 0
        raise e
    
    if proceed:
        move_file(srcfile,dest_dir)
        #os.remove(srcfile) # remove old encoding file
        os.rename(trgfile, srcfile) # rename new encoding

def get_cue_file_list(directory):
    result = []
    for root, dirs, files in os.walk(directory):
        dirs[:] = [d for d in dirs if d not in ['venv', 'cmake-build-debug', '[原始文件]','backup']]
        for filename in files:
            # your filter
            if re.search(r'(\.cue)$', filename):
                result.append(os.path.join(root, filename))
    return result

def check_audio_exists(file):
    directory = os.path.dirname(file)
    name = os.path.splitext(os.path.basename(file))[0]
    wavfile = os.path.join(directory,name)+".wav"
    apefile = os.path.join(directory,name)+".ape"
    flacfile = os.path.join(directory,name)+".flac"
    if os.path.isfile(wavfile):
        return wavfile
    elif os.path.isfile(apefile):
        run = convertape2flac(apefile,flacfile)
        dest_dir = os.path.join(os.path.dirname(apefile),'backup')
        if(not run.returncode):
            move_file(apefile,dest_dir)
            return flacfile
        else:
            print("Failed to convert ape to flac file")
    elif os.path.isfile(flacfile):
        return flacfile
    else:
        return 0

def convertape2flac(apefile,flacfile):
    r = subprocess.run(['ffmpeg', '-i', apefile, flacfile],
        capture_output=True, text=True, check=True, cwd=os.path.dirname(apefile))
    with Path(os.path.join(os.path.dirname(apefile),"log.convert")).expanduser().open("w") as output:
        output.write(r.stdout)
    if r.stderr:
        logging.warn(r.stderr)
    return r

def splitwavfilewithcue(cuefile):
    audiofile = check_audio_exists(cuefile)
    if audiofile:
        # split wav file with cue sheet
        run = dosplit(cuefile,audiofile)
        dest_dir = os.path.join(os.path.dirname(cuefile),'backup')
        if(not run.returncode):
            move_file(audiofile,dest_dir)
    else:
        print("Error! Split exception. No audiofile found. Could be that you've already done spliting.")

    
def dosplit(cuefile,audiofile):
    #tracksplit --cue utf-8.cue *.wav --musicbrainz-server 127.0.0.1 --musicbrainz-port 8000 --no-freedb --format="%(track_number)2.2d - %(track_name)s.%(suffix)s
    r = subprocess.run(
        ['tracksplit', '--cue', cuefile, audiofile,
         "--musicbrainz-server", "127.0.0.1",
         "--musicbrainz-port", "8000",
         "--no-freedb",
         "--format=%(track_number)2.2d - %(track_name)s.%(suffix)s"],
        capture_output=True, text=True, check=True, cwd=os.path.dirname(cuefile))
    with Path(os.path.join(os.path.dirname(cuefile),"log.split")).expanduser().open("w") as output:
        output.write(r.stdout)
    if r.stderr:
        logging.warn(r.stderr)
    return r

def remove_directory_with_files(directory):
    for root, dirs, files in os.walk(directory):
        for f in files:
            os.unlink(os.path.join(root, f))
        for d in dirs:
            shutil.rmtree(os.path.join(root, d))
    shutil.rmtree(directory)

def remove_file(filename):
    if os.path.isfile(filename):
        os.unlink(filename)


def get_backup_dir_list(directory):
    result = []
    for root, dirs, files in os.walk(directory):
        for dir in dirs:
            if dir == "backup":
                result.append(os.path.join(root,dir))
        dirs[:] = [d for d in dirs if d not in ['backup']]
    return result

def remove_backup_dirs(directory):
    backup_dirs = get_backup_dir_list(directory)
    for backup_dir in backup_dirs:
        print("Removing directory: " +backup_dir)
        remove_directory_with_files(backup_dir)

def win2unix(file):
    # replacement strings
    WINDOWS_LINE_ENDING = b'\r\n'
    UNIX_LINE_ENDING = b'\n'

    with open(file, 'rb') as open_file:
        content = open_file.read()
        
    # Windows ➡ Unix
    print("Converting windows file to Unix file!")
    content = content.replace(WINDOWS_LINE_ENDING, UNIX_LINE_ENDING)

    # Unix ➡ Windows
    # content = content.replace(UNIX_LINE_ENDING, WINDOWS_LINE_ENDING)

    with open(file, 'wb') as open_file:
        open_file.write(content)

def convertandsplitall(directory):
    cue_files = get_cue_file_list(directory)
    possible_encoding_chinese = ["Big5", "GB2312", "GB18030", "EUC-TW", "HZ-GB-2312", "ISO-2022-CN"]
    for cue_file in cue_files:
        print(cue_file)
        encodingtype = get_encoding_type(cue_file)
        possible_encoding = possible_encoding_chinese.copy()
        possible_encoding.insert(0,encodingtype)
        print("encoding type:" + str(encodingtype))
        #print(encoding)
        if encodingtype == "utf-8":
            splitwavfilewithcue(cue_file)
        else:
            #win2unix(cue_file)
            proceed = 1
            try:
                print("converting cue file to utf-8 format")
                #convert2utf8(cue_file,encodingtype)
                proceed = flexible_convert(cue_file,possible_encoding)

            except UnicodeDecodeError:
                print('Decode Error: ' + cue_file)
                proceed = 0
            except UnicodeEncodeError:
                print('Encode Error')
                proceed = 0
            
            if proceed:
                splitwavfilewithcue(cue_file)
            else:
                print("stop continuing due to error!")
                raise ValueError("cue files cannot be converted to utf-8 encoding!")


if __name__ == '__main__':   
    directory = "/media/truenas/MusicChinese/梁咏琪"
    #directory = "/media/truenas/MusicChinese/刘德华/PT80.1992.刘德华.谢谢你的爱/"
    # for filename in os.listdir(directory):
    #     print(filename)
    
    # convertandsplitall(directory)
    
    remove_backup_dirs(directory)

