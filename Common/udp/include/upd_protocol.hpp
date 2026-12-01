#pragma once

namespace udp{
    /*
        * KEY   #BADAF
        * Sequence Number //Sequence number should roll over at 255 unsigned
        * Binary Rep of controls 32 bit
        * Time sent // hh:mm:ss:ms
        * JSON File
        * Setter function for JSON file
    */


    /*
        * Check the key
        * Checksum
        * Check the sequence number
        * Parse JSON file
        * Get functions for each piece of info
        * Store info in struct
        * Time recieved // hh:mm:ss:ms
        * Unpack JSON file
    */


    /* Turner
        * Bit Logic //L
        * Receieve UDP packet
        * Parse UDP packet and save integer with states
        * Determine what states have changed
        * Send updates to worker pis via TCP sockets
    */


}