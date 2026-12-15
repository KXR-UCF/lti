#pragma once

#include <string>

namespace udp{

    struct packet{
        std::string key; //identifier for packet
        uint8_t sequenceNumber; //Sequence Number rolls over at 255 unsigned
        uint32_t controlStates; //Binary representation of controls in 32 bit
        uint64_t timeSent; //Time sent in mm (will be changed into hh:mm:ss:ms format after sending)
        uint32_t checksum; //Checksum for packet integrity
    };

    class server{
        public:

        private:
    };


    class receiver{
        public:

        private:

    };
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