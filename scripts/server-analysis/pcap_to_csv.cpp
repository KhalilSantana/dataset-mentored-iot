#include <iostream>
#include <fstream>
#include <pcap.h>
#include <iomanip>

int main(int argc, char *argv[]) {
    if (argc != 3) {
        std::cerr << "Usage: " << argv[0] << " <input pcap file> <output csv file>\n";
        return 1;
    }

    char errbuff[PCAP_ERRBUF_SIZE];
    pcap_t *pcap = pcap_open_offline(argv[1], errbuff);
    if (pcap == nullptr) {
        std::cerr << "Error reading pcap file: " << errbuff << std::endl;
        return 1;
    }

    std::ofstream outputFile(argv[2]);
    outputFile << "Timestamp,Packet Size\n";

    struct pcap_pkthdr *header;
    const u_char *data;

    // Determine the size of the file for progress calculation
    std::ifstream file(argv[1], std::ifstream::ate | std::ifstream::binary);
    std::streamsize fileSize = file.tellg();
    file.close();

    std::streamsize processedBytes = 0;
    std::streamsize dataChunkSize;
    int lastProgress = -1;

    int returnValue;
    while ((returnValue = pcap_next_ex(pcap, &header, &data)) == 1) {
        const double timestamp = header->ts.tv_sec + header->ts.tv_usec / 1'000'000.0;
        outputFile << std::fixed << std::setprecision(6) << timestamp << "," << header->len << "\n";

        // Estimate the size of data processed
        dataChunkSize = sizeof(struct pcap_pkthdr) + header->caplen;
        processedBytes += dataChunkSize;

        // Calculate and display progress
        if (fileSize > 0) {
            int progress = static_cast<int>((processedBytes * 100.0) / fileSize);
            if (progress > lastProgress) {
                std::cout << "\rProgress: " << progress << "%";
                std::cout.flush();
                lastProgress = progress;
            }
        }
    }

    if (returnValue == -1) {
        std::cerr << "Error reading pcap file: " << pcap_geterr(pcap) << std::endl;
        pcap_close(pcap);
        return 1;
    }

    std::cout << "\nFinished processing packets.\n";

    pcap_close(pcap);
    outputFile.close();
    std::cout << "CSV file created successfully.\n";

    return 0;
}
