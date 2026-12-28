idf_component_register(SRCS "edge.c" "vision.c" INCLUDE_DIRS "." REQUIRES esp_timer esp_rom driver esp_wifi esp_netif nvs_flash lwip)
