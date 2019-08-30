'''
Author: Amin Gholamzadeh
Copyright (c) 2019 Omnicom Balfour Beatty
-----
Last Modified: Fri Aug 30 2019
Modified By: Amin Gholamzadeh
-----
Created Date: Monday, July 29th 2019, 12:16:56 pm

-----
HISTORY:
Date      	By	Comments
----------	---	----------------------------------------------------------
'''
# -*- coding:utf-8 -*-
import struct
import binascii
import logging
import random
from enum import Enum
import time, datetime
import socket, ipaddress

try:
    from StringIO import StringIO
except ImportError:
    from io import StringIO
    

'''
Taken from updatedlg.cpp with added comments from AG
struct UpdateDataRecord /*This is sent/received to/from the UDP Packet */
{
      DWORD dwIdKey; /* ==0x4255524E*/
      BYTE bNetBurnerPktType; /* == 'A' */
      BYTE bAction; /* The Action, or the Result */
      BYTE bExtra1; /* The extras are used to keep the Packet DWORD alligned. */
      BYTE bExtra2; /* The extras are used to keep the Packet DWORD alligned. */
      DWORD Random_Record_Num; /*Randomly choosed ID for verification */
      DWORD dwThisAddr; /* 
      DWORD dwThisLen; /* This is Length of data bytes (i.e. not including 20bytes of header) if we're sending data
                            otherwise this is the total recordlength! (AG) */
      BYTE bData[4]; /* Actually up to 500 bytes long */
};

'''

class updaterError (Exception):
    '''updater base excetopn'''
    pass

class srecError (Exception):
    '''srec base exception'''
    pass


class UPDATE_ACTION (Enum):
    START = 1
    DATA = 2
    EXECUTE = 3
    REBOOT = 4

class UPDATE_RESULT (Enum):
    ACK=                 (0)
    AUTH_NEEDED=         (1)
    AUTH_FAILED=         (2)
    NOMEM=               (3)
    SHUTDOWN_FAILED=     (4)
    RECORD_MISMATCH=     (5)
    CSUM_FAILED=         (6)
    OUTOF_SEQUENCE=      (7)
    ERROR=               (8)



class eState (Enum):
    '''state machine for updater'''
    STARTING    =0 
    NEED_PASSWORD=1
    AUTH_FAILED =2
    SENDING_DATA=3
    PROGRAMMING =4
    REBOOT_WAIT =5
    COMPLETE    =6

class updater (object):
    VERIFY_FROM_PC_TO_NDK=  (0x4255524E) #BURN
    VERIFY_FROM_NDK_TO_PC=  (0x4E455442) #NETB
    UDP_NETBURNERID_PORT=   (0x4E42) #NB
    NBAUTO_UPDATE=          'A'

    FIRSTDEF_TIMEOUT= (100) #10 Seconds
    MAX_RETRY=   (5)
    MAX_DATABLOCK= (470)

    PROGRESS_UPDATE_RATE = 10

    def __init__(self, srec, ipaddr = None, username='bbr', password='BBRail!', sock=None, rebootAfterCompletion= True):
        self.userName = username
        self.passWord = password
        self.ipaddr = ipaddr
        self.rebootAfter = rebootAfterCompletion
        self.record = srec

        if sock is None:
            #create
            pass
        else:
            self.sock = sock
        
        self.nLastRTT=0
        self.nRetries = 0
        self.nOutOfOrder = 0
        self.nMaxRetry = 0
        self.state = eState.STARTING 
        self.baseAddr =  self.record.get_baseAddr()
        self.recordLen = self.record.get_recordLen()
        self.checksum = self.record.get_checksum()
        
        self.current_acked_addr = self.baseAddr
        self.current_sent_addr = self.baseAddr
        self.random_number = random.randint(0x0, 0xFFFFFFFF)
        self.__packStruct = struct.Struct ("!Lc3B3L")
        self._udpSendBuffer = bytearray (1024+self.__packStruct.size)

        self.__last_tickerCnt = None
        self.__lastProgPerc = 0
        self.progress = 0
        
    def start(self):
        self._sendPacket()

    def ticker(self):
        if self.__last_tickerCnt is None:
            self.__last_tickerCnt = int(time.time()*10) #100ms
            
        curr_tickCnt= int (time.time()*10) 
        tickCntDiff = curr_tickCnt - self.__last_tickerCnt
        self.__last_tickerCnt = curr_tickCnt 

        #update progress bar
        if (self.progress - self.__lastProgPerc > self.PROGRESS_UPDATE_RATE): #update progress bar every PROGRESS_UPDATE_RATE% 
            logging.info("[{}] Progress {}".format(self.ipaddr, self.progress))
            self.__lastProgPerc = self.progress
        

        if self.state != eState.NEED_PASSWORD:
            self.ntimeoutCount = self.ntimeoutCount - tickCntDiff

            if (self.ntimeoutCount <= 0):
                self._sendPacket()
                self.nRetries += 1
                logging.debug ("[{}] retry number {}".format(self.ipaddr, self.nRetries))

                if self.nRetries > self.MAX_RETRY:
                    raise updaterError ("Programming Failed with timeout")

    def processPacket (self, buffer):
        packetLen = len (buffer)
        idKey, NBPktType, action, extra1, extra2, randomRecordNum, thisAddr, thisLen =  (
            self.__packStruct.unpack_from (buffer=buffer, offset=0))

        action = UPDATE_RESULT (action)
        if (randomRecordNum != self.random_number):
            raise updaterError("Naughty Random Number!")
        
        self.nRetries = 0
        if (action == UPDATE_RESULT.RECORD_MISMATCH):
            raise updaterError("Record Mismatch!")

        ### Starting the state 'Switch'
        if (self.state == eState.AUTH_FAILED):
            raise updaterError ("Authentication failed!")
        
        elif (self.state == eState.NEED_PASSWORD or self.state == eState.STARTING):
            ## Starting second 'Switch' based on action
            if action == UPDATE_RESULT.ACK:
                self.state = eState.SENDING_DATA

                #check to see if we have a platofrm name 
                if (packetLen > self.__packStruct.size):
                    rx_platformName = buffer [self.__packStruct.size:packetLen].decode()
                    logging.info("[{}] Received Device info: {}".format (self.ipaddr, rx_platformName))
                    if (self.record.get_header() not in rx_platformName):
                        raise updaterError("File platform: {}, device platform: {}".format (
                            self.record.get_header(), rx_platformName)) 
               
                self._sendPacket()

            elif action == UPDATE_RESULT.AUTH_NEEDED:
                self.state = eState.NEED_PASSWORD
                self._sendPacket()

            elif action == UPDATE_RESULT.AUTH_FAILED:
                raise updaterError ("Authentication failed!")
                
            elif action == UPDATE_RESULT.NOMEM:
                raise updaterError ("The Netburner Board has insufficient RAM to complete this operation!")
                
            elif action == UPDATE_RESULT.SHUTDOWN_FAILED:
                raise updaterError ("The Netburner Board refused to shutdown.")
        
        elif self.state == eState.SENDING_DATA:
            if action == UPDATE_RESULT.ACK:
                self.current_acked_addr = thisAddr
                if self.current_acked_addr >= self.baseAddr + self.recordLen:
                    #completed
                    if self.rebootAfter:
                        self.state= eState.REBOOT_WAIT
                    else:
                        self.state= eState.PROGRAMMING
                    
                    self.progress = 100
                
                else:
                    #not completed yet
                    self.progress = int(100 * (self.current_acked_addr - self.baseAddr) / self.recordLen)
                    self.nLastRTT = self.nLastInterval - self.ntimeoutCount

                self._sendPacket()
            
            else:
                if action == UPDATE_RESULT.OUTOF_SEQUENCE:
                    logging.debug("[{}] packet out of sequence {}".format(self.ipaddr, self.nOutOfOrder))
                    logging.debug ("rxAddr:{}, lastAckdAddr {}".format(hex(thisAddr), hex(self.current_acked_addr)))
                    self.current_acked_addr = thisAddr
                    self.nOutOfOrder += 1
                    self._sendPacket ()
                else:
                    logging.warning("[{}] unknown action".format(self.ipaddr))

        elif (self.state == eState.REBOOT_WAIT or self.state == eState.PROGRAMMING):
            if action == UPDATE_RESULT.ACK:
                self.state = eState.COMPLETE
                self._sendPacket()

            elif action == UPDATE_RESULT.CSUM_FAILED:
                raise updaterError("checksum failed")
                
        elif self.state == eState.COMPLETE:
            logging.debug("[{}] updater::process()- completed".format(self.ipaddr))

    def isComplete (self):
        return self.state == eState.COMPLETE
        
    def _sendDataRecord(self, action, thisAddr, thisLen, data= None, srecReadIndex = None,):
        '''
        if data is supplied, it is appended at the end of header and the UDPlength is calculated from header+data length
        if data is not supplied, SREC is read starting from srecReadIndex for a total of thisAddr bytes and appended to header. UDPlength would be thisLen+ header length
        '''

        self.__packStruct.pack_into (self._udpSendBuffer, 0, self.VERIFY_FROM_PC_TO_NDK, 
                                    self.NBAUTO_UPDATE.encode('ascii'), action.value, 0, 0, 
                                    self.random_number, thisAddr, thisLen)

        UDPlength = self.__packStruct.size #header size 

        if data:
            self._udpSendBuffer [self.__packStruct.size: len(data) +self.__packStruct.size] = data
            UDPlength += len (data)
        else:
            self._udpSendBuffer [self.__packStruct.size: thisLen +self.__packStruct.size] = self.record.get_dataSlice (index=srecReadIndex, nBytes=thisLen)
            UDPlength += thisLen

        #send udpsendbuffer 
        self.sock.sendto (self._udpSendBuffer [0:UDPlength], (self.ipaddr, self.UDP_NETBURNERID_PORT))

    def _calcTimeout (self):
        if self.nLastRTT<=0:
            return 4
        else:  
            return 4*self.nLastRTT

    def _sendPacket (self):
        ###############
        if self.state == eState.STARTING:
            self._sendDataRecord (action=UPDATE_ACTION.START, thisAddr=self.baseAddr, thisLen=self.recordLen, data=bytearray(4))
            self.ntimeoutCount = self.FIRSTDEF_TIMEOUT

        ##############
        elif self.state == eState.NEED_PASSWORD:
            data = self.userName.encode('ascii') + b'\x00' + self.passWord.encode('ascii') + b'\x00'
            self._sendDataRecord (action=UPDATE_ACTION.START,  thisAddr=self.baseAddr , thisLen=self.recordLen, data=data)
            self.ntimeoutCount = self.FIRSTDEF_TIMEOUT
            self.nLastInterval = self.FIRSTDEF_TIMEOUT
        
        #############
        elif self.state == eState.AUTH_FAILED:
            pass

        #####################
        elif self.state == eState.SENDING_DATA:
            thisAddr= self.current_acked_addr
            if (thisAddr + self.MAX_DATABLOCK) > self.baseAddr+self.recordLen:
                self.ntimeoutCount = self._calcTimeout()
                self.nLastInterval = self.ntimeoutCount
                thisLen= self.baseAddr + self.recordLen - thisAddr
            else:
                thisLen = self.MAX_DATABLOCK
                if thisAddr < self.baseAddr+ self.MAX_DATABLOCK:
                    self.nLastInterval= self.FIRSTDEF_TIMEOUT
                else:
                    self.nLastInterval= self._calcTimeout()
                
                self.ntimeoutCount= self.nLastInterval
                self.expectedNextAck= thisAddr+thisLen

            offset = thisAddr - self.baseAddr
            self._sendDataRecord (action=UPDATE_ACTION.DATA, thisAddr=thisAddr, thisLen=thisLen, srecReadIndex=offset)
            self.current_sent_addr = self.current_acked_addr+ thisLen
        
        ######################
        elif self.state == eState.PROGRAMMING:
            self._sendDataRecord (action=UPDATE_ACTION.EXECUTE, thisAddr=self.baseAddr+self.recordLen,
                                    thisLen=self.checksum, data=bytearray(4))
            self.ntimeoutCount= self.FIRSTDEF_TIMEOUT
        
        ################TODO: This seems dodgy? confrim 
        elif self.state == eState.REBOOT_WAIT:
            self._sendDataRecord (action=UPDATE_ACTION.REBOOT, thisAddr=self.baseAddr+self.recordLen,
                                    thisLen=self.checksum, data=bytearray(4))
            self.ntimeoutCount = self.FIRSTDEF_TIMEOUT
            self._sendDataRecord (action=UPDATE_ACTION.REBOOT, thisAddr=self.baseAddr+self.recordLen,
                                    thisLen=self.checksum, data=bytearray(4))

        ############################
        elif self.state == eState.COMPLETE:
            pass
   
class srec(object):
    def __init__(self, filename=None):
        self.header = None
        self.data = bytearray ()
        self.execution_start_address = 0
        self.first_addr = 0
        self.codelen = 0
        self.checksum = 0
        
        with open (filename, 'r') as fin:
            file_string = fin.read()
        
        self.add_srec (file_string)

        infoObj = {"first_add": hex(self.first_addr), "last_addr": hex(self.last_addr), "codeStart_add" : hex(self.execution_start_address), 
                    "header": self.header, "code-length":self.codelen, "checksum": self.get_checksum()}

        logging.info (infoObj)

    def get_checksum(self):
        
        #send it weve calculated it before
        if self.checksum:
            return self.checksum
        
        #else:
        csum_struct = struct.Struct("!4B")
        dwcsum = 0

        for i in range (0, self.codelen, 4):
            buffbytes = self.get_dataSlice(i,4)
            num = csum_struct.pack( buffbytes[0],
                                    buffbytes[1],
                                    buffbytes[2],
                                    buffbytes[3])
            dwcsum += int.from_bytes(num, byteorder='big')

        self.checksum = dwcsum & 0xFFFFFFFF
        return self.checksum
        

    def get_header(self):
        return self.header
        
    def get_baseAddr(self):
        return self.first_addr
    
    def get_recordLen(self):
        return self.codelen

    def get_dataSlice (self, index, nBytes):
        if index >= self.get_recordLen():
            return None
        if index + nBytes < self.get_recordLen():
            return self.data [index:index+nBytes]
        else:
            return self.data [index:self.get_recordLen()]
        
    def add_srec (self, records):
        """Add given Motorola S-Records string. 
        """
        curr_addr = 0
        for record in StringIO(records):
            type_, address, size, data = self.unpack_srec(record.strip())

            if type_ == '0':
                self.header = data
            elif type_ in '123':
                if curr_addr == 0:
                    self.first_addr = address
                    curr_addr = address
                elif curr_addr > address:
                        raise srecError(
                            "Srecords must be in ascending order {:x} {:x}".format(curr_addr, address))
                else:
                    #fill with zeros
                    self.data += bytearray (address - curr_addr) 

                #TODO: Ineffiecent; Make one big RAM allocation and add to it
                self.data += data 
                curr_addr += len(data)

            elif type_ in '789':
                self.execution_start_address = address

        #pad the record up to 4 byte length
        while (curr_addr & 0x03):
            curr_addr += 1
            self.data += bytearray (1)

        #At this point we have loaded the s record into ram.
        #first_addr = the beginning address...
        #cur_address= last address
        #execution_addr is the address that execution should start at

        self.last_addr = curr_addr
        self.codelen = self.last_addr - self.first_addr


    def is_srec(self, records):
        try:
            self.unpack_srec(records.partition('\n')[0].rstrip())
        except srecError:
            return False
        else:
            return True
            
    def crc_srec(self, hexstr):
        """Calculate the CRC for given Motorola S-Record hexstring.
        """

        crc = sum(bytearray(binascii.unhexlify(hexstr)))
        crc &= 0xff
        crc ^= 0xff

        return crc

    def unpack_srec(self, record):
        """Unpack given Motorola S-Record record into variables.
        """

        # Minimum STSSCC, where T is type, SS is size and CC is crc.
        if len(record) < 6:
            raise srecError("record '{}' too short".format(record))

        if record[0] != 'S':
            raise srecError(
                "record '{}' not starting with an 'S'".format(record))

        type_ = record[1]
        if (type_ == '0'):
            return (type_, None, None, record[2:])

        size = int(record[2:4], 16)

        if type_ in '0159':
            width = 4
        elif type_ in '268':
            width = 6
        elif type_ in '37':
            width = 8
        else:
            raise srecError(
                "expected record type 0..3 or 5..9, but got '{}'".format(type_))

        data_offset = (4 + width)
        crc_offset = (4 + 2 * size - 2)

        address = int(record[4:data_offset], 16)
        data = binascii.unhexlify(record[data_offset:crc_offset])
        actual_crc = int(record[crc_offset:], 16)
        expected_crc = self.crc_srec(record[2:crc_offset])

        if actual_crc != expected_crc:
            raise srecError(
                "expected crc '{:02X}' in record {}, but got '{:02X}'".format(
                    expected_crc,
                    record,
                    actual_crc))

        return (type_, address, size - 1 - width // 2, data)




def get_ipaddr_list(iplist, ipfile):
    if ipfile and iplist:
        raise Exception ("Use either a file or a list of IPs as arguments. Both provided")
    elif (not ipfile) and (not iplist):
        raise Exception ("Use either a file or a list of IPs as arguments. Neither provided")
    
    return_list = []
    if iplist:
        for item in iplist:
            try:
                ipaddress.ip_address (item)
            except:
                logging.warning("wrong ip address {}".format(item))
            else:           
                return_list.append (item)

    elif ipfile:   
        #IPs passed as file: open the file and read them
        with open (ipfile, 'r', newline="\r\n") as f:
            for lines in f:
                lines = lines.rstrip()

                try:
                    ipaddress.ip_address (lines)
                except:
                    logging.warning("wrong ip address {}".format(lines))
                else:
                    return_list.append(lines)
    
    logging.debug("IPs: {}".format(return_list))
    return return_list

def output_result (success=False, ipaddr=""):
    with open ("results.txt", mode='a') as of:
        status = "successful" if success else "failed"
        text = "[{}] [{}] {} \r\n".format(datetime.datetime.now(), ipaddr, status)
        of.write (text)


def output_result_all (success=False, updaterDict=None):
    '''
    set status for all remaining nodes
    @param updaterDict: dictionary with ipaddresses being kw
    '''
    if not updaterDict:
        return
        
    with open ("results.txt", mode='a') as of:
        status = "successful" if success else "failed"
        time = datetime.datetime.now()

        for ip in updaterDict:
            text = "[{}] [{}] {} \r\n".format(time, ip, status)
            of.write (text)




    