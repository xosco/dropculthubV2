#include <windows.h>
#include <random>
#include <thread>
#include <atomic>

// Глобальные флаги для управления
std::atomic<bool> recoil_active(false);
std::atomic<float> recoil_val(2.0f);

extern "C" {
    __declspec(dllexport) void SetRecoilStrength(float strength) {
        recoil_val.store(strength);
    }

    __declspec(dllexport) void StopRecoil() {
        recoil_active.store(false);
    }

    __declspec(dllexport) void StartRecoil(float strength) {
        if (recoil_active.load()) return; 
        
        recoil_val.store(strength);
        recoil_active.store(true);

        std::random_device rd;
        std::mt19937 gen(rd());

        while (recoil_active.load()) {
            // Проверка ЛКМ (0x01)
            if (GetAsyncKeyState(0x01) & 0x8000) {
                float current_s = recoil_val.load();

                std::uniform_real_distribution<float> dist_y(0.85f, 1.15f);
                std::uniform_real_distribution<float> dist_x(-0.5f, 0.5f);

                int move_y = static_cast<int>(current_s * dist_y(gen));
                int move_x = static_cast<int>(dist_x(gen));

                // MOUSEEVENTF_MOVE = 0x0001
                mouse_event(0x0001, move_x, move_y, 0, 0);

                std::this_thread::sleep_for(std::chrono::milliseconds(10));
            } else {
                std::this_thread::sleep_for(std::chrono::milliseconds(20));
            }
        }
    }
}