#include "child_process.h"

#include <atomic>
#include <mutex>
#include <thread>

#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#else
#include <fcntl.h>
#include <signal.h>
#include <sys/wait.h>
#include <unistd.h>

#include <cerrno>
#include <cstring>
#endif

namespace launcher {

namespace {
// Corta el texto recibido en lineas completas; lo que queda sin salto se guarda para la proxima vez.
void split_lines(std::string &pending, const char *data, size_t n, std::vector<std::string> &out) {
    pending.append(data, n);
    size_t pos;
    while ((pos = pending.find('\n')) != std::string::npos) {
        std::string line = pending.substr(0, pos);
        if (!line.empty() && line.back() == '\r') line.pop_back();
        out.push_back(std::move(line));
        pending.erase(0, pos + 1);
    }
}
}  // namespace

struct Process::Impl {
    std::mutex mutex;
    std::vector<std::string> lines;
    std::thread reader;
    std::atomic<bool> eof{false};
#ifdef _WIN32
    HANDLE process = nullptr;
    HANDLE pipe_read = nullptr;
#else
    pid_t pid = -1;
    int pipe_read = -1;
#endif
};

Process::Process() = default;

Process::~Process() {
    if (impl_) stop();
}

#ifdef _WIN32

namespace {
std::wstring widen(const std::string &s) {
    if (s.empty()) return {};
    int n = MultiByteToWideChar(CP_UTF8, 0, s.data(), (int)s.size(), nullptr, 0);
    std::wstring w(n, L'\0');
    MultiByteToWideChar(CP_UTF8, 0, s.data(), (int)s.size(), w.data(), n);
    return w;
}
}  // namespace

std::string Process::start(const Command &c) {
    if (impl_) stop();
    impl_ = std::make_unique<Impl>();
    exit_code_ = -1;
    SECURITY_ATTRIBUTES sa{sizeof(sa), nullptr, TRUE};
    HANDLE read_end = nullptr, write_end = nullptr;
    if (!CreatePipe(&read_end, &write_end, &sa, 0)) return "no se pudo crear la tuberia";
    SetHandleInformation(read_end, HANDLE_FLAG_INHERIT, 0);
    std::string line = quote_windows(c.exe);
    for (const auto &a : c.args) line += " " + quote_windows(a);
    std::wstring wline = widen(line), wcwd = widen(c.cwd);
    STARTUPINFOW si{};
    si.cb = sizeof(si);
    si.dwFlags = STARTF_USESTDHANDLES;
    si.hStdOutput = write_end;
    si.hStdError = write_end;
    // La entrada del hijo es NUL (heredable): el launcher es una ventana y su propia entrada estandar puede no existir, y un hijo con una
    // entrada invalida hace fallar a programas como sha256sum (\"failed to set file descriptor text/binary mode\"), que el script de preparacion usa.
    HANDLE nul_in = CreateFileW(L"NUL", GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE, &sa, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, nullptr);
    si.hStdInput = nul_in != INVALID_HANDLE_VALUE ? nul_in : GetStdHandle(STD_INPUT_HANDLE);
    PROCESS_INFORMATION pi{};
    // Entorno: el actual mas las variables de la orden (las de la orden ganan; los nombres no distinguen mayusculas en Windows).
    std::wstring env_block;
    if (!c.env.empty()) {
        std::vector<std::wstring> extra;
        for (const auto &e : c.env) extra.push_back(widen(e.first) + L"=" + widen(e.second));
        auto same_name = [](const std::wstring &a, const std::wstring &b) {
            const size_t ea = a.find(L'='), eb = b.find(L'=');
            return ea == eb && _wcsnicmp(a.c_str(), b.c_str(), ea) == 0;
        };
        if (wchar_t *cur = GetEnvironmentStringsW()) {
            for (const wchar_t *p = cur; *p; p += wcslen(p) + 1) {
                const std::wstring entry = p;
                bool overridden = false;
                for (const auto &x : extra) overridden = overridden || (entry[0] != L'=' && same_name(entry, x));
                if (!overridden) env_block += entry + std::wstring(1, L'\0');
            }
            FreeEnvironmentStringsW(cur);
        }
        for (const auto &x : extra) env_block += x + std::wstring(1, L'\0');
        env_block += std::wstring(1, L'\0');
    }
    const BOOL ok = CreateProcessW(nullptr, wline.data(), nullptr, nullptr, TRUE, CREATE_NO_WINDOW | (env_block.empty() ? 0 : CREATE_UNICODE_ENVIRONMENT), env_block.empty() ? nullptr : env_block.data(),
                                   wcwd.empty() ? nullptr : wcwd.c_str(), &si, &pi);
    const DWORD err = GetLastError();
    CloseHandle(write_end);
    if (nul_in != INVALID_HANDLE_VALUE) CloseHandle(nul_in);
    if (!ok) {
        CloseHandle(read_end);
        impl_.reset();
        return "no se pudo lanzar " + c.exe + " (error " + std::to_string(err) + ")";
    }
    CloseHandle(pi.hThread);
    impl_->process = pi.hProcess;
    impl_->pipe_read = read_end;
    Impl *im = impl_.get();
    im->reader = std::thread([im] {
        char buf[4096];
        std::string pending;
        DWORD got;
        while (ReadFile(im->pipe_read, buf, sizeof(buf), &got, nullptr) && got) {
            std::vector<std::string> out;
            split_lines(pending, buf, got, out);
            std::lock_guard<std::mutex> g(im->mutex);
            for (auto &l : out) im->lines.push_back(std::move(l));
        }
        if (!pending.empty()) {
            std::lock_guard<std::mutex> g(im->mutex);
            im->lines.push_back(pending);
        }
        im->eof = true;
    });
    return {};
}

bool Process::running() {
    if (!impl_ || !impl_->process) return false;
    DWORD code = 0;
    if (WaitForSingleObject(impl_->process, 0) == WAIT_TIMEOUT) return true;
    GetExitCodeProcess(impl_->process, &code);
    exit_code_ = (int)code;
    return false;
}

void Process::stop() {
    if (!impl_) return;
    if (impl_->process) {
        if (WaitForSingleObject(impl_->process, 0) == WAIT_TIMEOUT) TerminateProcess(impl_->process, 1);
        WaitForSingleObject(impl_->process, 5000);
        CloseHandle(impl_->process);
        impl_->process = nullptr;
    }
    if (impl_->reader.joinable()) impl_->reader.join();
    if (impl_->pipe_read) CloseHandle(impl_->pipe_read);
    impl_->pipe_read = nullptr;
}

#else  // POSIX

std::string Process::start(const Command &c) {
    if (impl_) stop();
    impl_ = std::make_unique<Impl>();
    exit_code_ = -1;
    int fds[2], errfd[2];
    if (pipe(fds) != 0) return std::string("no se pudo crear la tuberia: ") + std::strerror(errno);
    // Tuberia de error: se cierra sola si exec funciona; si falla, el hijo escribe errno y el padre lo ve (si no, start() diria que arranco).
    if (pipe(errfd) != 0 || fcntl(errfd[1], F_SETFD, FD_CLOEXEC) == -1) {
        close(fds[0]);
        close(fds[1]);
        impl_.reset();
        return std::string("no se pudo crear la tuberia de error: ") + std::strerror(errno);
    }
    std::vector<std::string> argv_s{c.exe};
    argv_s.insert(argv_s.end(), c.args.begin(), c.args.end());
    std::vector<char *> argv;
    for (auto &a : argv_s) argv.push_back(a.data());
    argv.push_back(nullptr);
    const pid_t pid = fork();
    if (pid < 0) {
        close(fds[0]);
        close(fds[1]);
        close(errfd[0]);
        close(errfd[1]);
        impl_.reset();
        return std::string("fork fallo: ") + std::strerror(errno);
    }
    if (pid == 0) {
        dup2(fds[1], 1);
        dup2(fds[1], 2);
        close(fds[0]);
        close(fds[1]);
        close(errfd[0]);
        for (const auto &kv : c.env) setenv(kv.first.c_str(), kv.second.c_str(), 1);
        int e = 0;
        if (!c.cwd.empty() && chdir(c.cwd.c_str()) != 0) {
            e = errno;
        } else {
            execvp(argv[0], argv.data());
            e = errno;
        }
        if (write(errfd[1], &e, sizeof(e)) < 0) {}
        _exit(127);
    }
    close(fds[1]);
    close(errfd[1]);
    int child_errno = 0;
    ssize_t got_err;
    do {
        got_err = read(errfd[0], &child_errno, sizeof(child_errno));
    } while (got_err < 0 && errno == EINTR);
    close(errfd[0]);
    if (got_err == (ssize_t)sizeof(child_errno)) {  // exec (o chdir) fallo en el hijo
        int status = 0;
        waitpid(pid, &status, 0);
        close(fds[0]);
        impl_.reset();
        return "no se pudo lanzar " + c.exe + ": " + std::strerror(child_errno);
    }
    impl_->pid = pid;
    impl_->pipe_read = fds[0];
    Impl *im = impl_.get();
    im->reader = std::thread([im] {
        char buf[4096];
        std::string pending;
        ssize_t got;
        while ((got = read(im->pipe_read, buf, sizeof(buf))) > 0) {
            std::vector<std::string> out;
            split_lines(pending, buf, (size_t)got, out);
            std::lock_guard<std::mutex> g(im->mutex);
            for (auto &l : out) im->lines.push_back(std::move(l));
        }
        if (!pending.empty()) {
            std::lock_guard<std::mutex> g(im->mutex);
            im->lines.push_back(pending);
        }
        im->eof = true;
    });
    return {};
}

bool Process::running() {
    if (!impl_ || impl_->pid <= 0) return false;
    int status = 0;
    const pid_t r = waitpid(impl_->pid, &status, WNOHANG);
    if (r == 0) return true;
    exit_code_ = (r == impl_->pid && WIFEXITED(status)) ? WEXITSTATUS(status) : -1;
    impl_->pid = -1;
    return false;
}

void Process::stop() {
    if (!impl_) return;
    if (impl_->pid > 0) {
        kill(impl_->pid, SIGTERM);
        int status = 0;
        bool gone = false;
        for (int i = 0; i < 250 && !gone; ++i) {  // hasta 5 s, como la rama de Windows; despues SIGKILL
            gone = waitpid(impl_->pid, &status, WNOHANG) != 0;
            if (!gone) usleep(20000);
        }
        if (!gone) {
            kill(impl_->pid, SIGKILL);
            waitpid(impl_->pid, &status, 0);
        }
        impl_->pid = -1;
    }
    if (impl_->reader.joinable()) impl_->reader.join();
    if (impl_->pipe_read >= 0) close(impl_->pipe_read);
    impl_->pipe_read = -1;
}

#endif

std::vector<std::string> Process::take_lines() {
    std::vector<std::string> out;
    if (!impl_) return out;
    std::lock_guard<std::mutex> g(impl_->mutex);
    out.swap(impl_->lines);
    return out;
}

}  // namespace launcher
