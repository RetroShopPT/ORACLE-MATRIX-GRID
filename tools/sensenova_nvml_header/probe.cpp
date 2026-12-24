#include <nvml.h>
#include <type_traits>
using Init=decltype(&nvmlInit_v2);
using Shutdown=decltype(&nvmlShutdown);
using GetDevice=decltype(&nvmlDeviceGetHandleByPciBusId_v2);
using Brand=decltype(&nvmlDeviceGetBrand);
static_assert(std::is_pointer_v<Init> && std::is_pointer_v<Shutdown> && std::is_pointer_v<GetDevice> && std::is_pointer_v<Brand>);
int probe(){nvmlDevice_t dev=nullptr;nvmlBrandType_t brand=NVML_BRAND_UNKNOWN;(void)dev;(void)brand;return NVML_SUCCESS+NVML_BRAND_QUADRO+NVML_BRAND_QUADRO_RTX+NVML_BRAND_NVIDIA_RTX;}
