"""Les tests n'ecrivent que dans un dossier jetable, ne parlent pas, et n'appellent jamais le vrai Claude."""
import atexit
import os
import shutil
import tempfile

D = tempfile.mkdtemp(prefix='claudia-tests-')
os.environ.update(CLAUDIA_DONNEES=D, CLAUDIA_LANGUE='fr')
atexit.register(shutil.rmtree, D, True)
