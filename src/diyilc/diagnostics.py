"""Bounded local diagnostics; no component names, field values or project contents."""
import faulthandler,logging,os,sys,threading
from logging.handlers import RotatingFileHandler
from pathlib import Path

log=logging.getLogger('diyilc')
_fault_file=None

def install():
 global _fault_file
 if log.handlers:return
 from .user_data import log_dir
 folder=log_dir()
 try:
  folder.mkdir(parents=True,exist_ok=True)
  handler=RotatingFileHandler(folder/'application.log',maxBytes=1_000_000,backupCount=3,encoding='utf-8')
  handler.setFormatter(logging.Formatter('%(asctime)s %(levelname)s %(message)s'))
  log.addHandler(handler);log.setLevel(logging.INFO)
  # Rotate fatal diagnostics on each start; bound retained history to two runs.
  fatal=folder/'fatal.log';previous=folder/'fatal-previous.log'
  if fatal.exists():fatal.replace(previous)
  _fault_file=fatal.open('w',encoding='utf-8');faulthandler.enable(_fault_file,all_threads=True)
 except OSError:
  log.addHandler(logging.NullHandler())
 old_hook=sys.excepthook
 def exception(kind,error,tb):
  log.error('Unhandled exception',exc_info=(kind,error,tb));old_hook(kind,error,tb)
 sys.excepthook=exception
 threading.excepthook=lambda args:log.error('Worker exception',exc_info=(args.exc_type,args.exc_value,args.exc_traceback))
 from .release_info import build_info
 import json
 log.info('Application startup %s',json.dumps(build_info(),sort_keys=True))
