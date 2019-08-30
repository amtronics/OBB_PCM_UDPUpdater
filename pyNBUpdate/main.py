'''
Author: Amin Gholamzadeh
Copyright (c) 2019 Omnicom Balfour Beatty
-----
Last Modified: Fri Aug 30 2019
Modified By: Amin Gholamzadeh
-----
Created Date: Wednesday, April 3rd 2019, 9:12:05 am

-----
HISTORY:
Date      	By	Comments
----------	---	----------------------------------------------------------
'''
# -*- coding:utf-8 -*-

# boilerplate for application startup:
import argparse, logging, socket, select
import pyNBUpdate.updater as updater
from os import listdir

# set up the log message format to give the date/time and the severity, as well as the actual message
logging.basicConfig(format='[%(asctime)s][%(levelname)s] %(message)s', level=logging.DEBUG)

def parseArgs():
	'''Sets up argument parser for command line arguments and generates help text for -h/--help args'''
	# configure parser
	parser = argparse.ArgumentParser(description='Application Title Here')
	parser.add_argument('--logging', metavar='logging-level', choices=['debug','info','warning','error','critical'], default='info', help='sets the logging level')
	parser.add_argument('--file', metavar='file', help='_APP.s19 file', required= True)
	parser.add_argument('--iplist', metavar='ipaddr-list', nargs="+", type=str, help='IP addresses', default=None, required= False)
	parser.add_argument('--ipfile', metavar='ipaddr-file', help='File name with list of IP addresses', default=None, required= False)
	
	# actually parse the arguments
	args = parser.parse_args()

	# update logging configuration:
	logging.getLogger().setLevel( getattr( logging, args.logging.upper() ) )
	# dump arguments parsed, including default values
	logging.debug( 'parsed arguments: {}'.format( args ) )

	return args
  
def main():
	# parse arguments, then go off and do what we're here for:
	args = parseArgs()  

	#get the IP Addresses
	listOfIPAddr =updater.get_ipaddr_list(iplist=args.iplist, ipfile=args.ipfile)


	record = updater.srec (filename = args.file)
	with socket.socket (socket.AF_INET, socket.SOCK_DGRAM) as s:
		logging.info("Binding UDP listener...")
		s.setblocking (False)
		s.bind (("", updater.updater.UDP_NETBURNERID_PORT)) #bind to all interfaces, NB default udp port

		updaters = {}
		for addr in listOfIPAddr:
			logging.debug("[{}] starting".format(addr))
			updaters [addr] = updater.updater (srec=record, ipaddr = addr, sock=s)
			updaters [addr].start() #send first packet

		remote=[]
		buff = bytearray()

		while len(updaters):
			delete_temp = []
			for u in updaters:
				try:
					updaters[u].ticker()
				except Exception as k:
					logging.error("[{}] {}".format (u ,k))
					delete_temp.append (u)	#add kw of object to be deleted after iteration
		
			for tmp in delete_temp:
				del updaters[tmp]
						
			readable, _, _ = select.select([s], [], [], 1)
			
			if readable:
				#socket should be readable hopefully now
				try:
					buff, remote = s.recvfrom (1024) #up to 1KB
				except:
					#socket had no data to receive probably
					pass
				else:
					try:
						updaters [remote[0]].processPacket (buff)
					except updater.updaterError as k:
						#### A Legit problem in the update - failed update
						logging.error("[{}] {}".format (remote[0] ,k))
						updater.output_result (success=False, ipaddr=remote[0])
						del updaters [remote[0]]
					except Exception as k:
						logging.exception ("Unknown Exception {}".format(k))
						logging.error("terminating the application with error")
						return
					
					else:
						#### Update was a complete success
						if (updaters [remote[0]].isComplete()):
							logging.info("[{}] Flash Programmed without Error".format(remote[0]))
							del updaters [remote[0]]
							updater.output_result (success=True, ipaddr=remote[0])


	# done:
	return



# catch handler for if we're invoked as 
#
#   python <script_name>.py
#
if __name__ == '__main__':
	main()

# eof
