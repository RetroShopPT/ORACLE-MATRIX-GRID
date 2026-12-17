import AppKit
import WebKit

final class OracleController: NSObject, NSApplicationDelegate, WKNavigationDelegate {
    private var window: NSWindow!
    private var web: WKWebView!
    private let report = FileManager.default.homeDirectoryForCurrentUser
        .appendingPathComponent("Developer/ORACLE-MATRIX-GRID/state/control-center.html")
    func applicationDidFinishLaunching(_ notification: Notification) {
        window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 1050, height: 760),
                          styleMask: [.titled, .closable, .miniaturizable, .resizable],
                          backing: .buffered, defer: false)
        window.title = "ORACLE Control Center"
        window.minSize = NSSize(width: 520, height: 420)
        window.center()
        let content = NSView()
        content.wantsLayer = true
        content.layer?.backgroundColor = NSColor.windowBackgroundColor.cgColor
        let config = WKWebViewConfiguration()
        config.websiteDataStore = .nonPersistent()
        web = WKWebView(frame: .zero, configuration: config)
        web.navigationDelegate = self
        let heading = NSTextField(labelWithString: "ORACLE")
        heading.font = NSFont.systemFont(ofSize: 20, weight: .semibold)
        let refresh = NSButton(title: "Refresh report", target: self, action: #selector(reloadReport))
        let finder = NSButton(title: "Show in Finder", target: self, action: #selector(showReport))
        let spacer = NSView()
        spacer.setContentHuggingPriority(.defaultLow, for: .horizontal)
        let toolbar = NSStackView(views: [heading, spacer, refresh, finder])
        toolbar.orientation = .horizontal
        toolbar.alignment = .centerY
        toolbar.spacing = 12
        [toolbar,web].forEach { view in
            view.translatesAutoresizingMaskIntoConstraints = false
            content.addSubview(view)
        }
        NSLayoutConstraint.activate([
            toolbar.leadingAnchor.constraint(equalTo: content.leadingAnchor, constant: 18),
            toolbar.trailingAnchor.constraint(equalTo: content.trailingAnchor, constant: -18),
            toolbar.topAnchor.constraint(equalTo: content.topAnchor, constant: 12),
            toolbar.heightAnchor.constraint(equalToConstant: 42),
            web.topAnchor.constraint(equalTo: toolbar.bottomAnchor, constant: 8),
            web.leadingAnchor.constraint(equalTo: content.leadingAnchor),
            web.trailingAnchor.constraint(equalTo: content.trailingAnchor),
            web.bottomAnchor.constraint(equalTo: content.bottomAnchor)
        ])
        window.contentView = content
        reloadReport()
        window.makeKeyAndOrderFront(nil)
        NSApplication.shared.activate(ignoringOtherApps: true)
    }
    @objc private func reloadReport() {
        guard FileManager.default.isReadableFile(atPath: report.path) else {
            web.loadHTMLString("<html><body style='font:16px system-ui;padding:24px'>No ORACLE report yet. Run oracle.py dashboard through the authorized local environment.</body></html>", baseURL: nil)
            return
        }
        web.loadFileURL(report, allowingReadAccessTo: report.deletingLastPathComponent())
    }
    @objc private func showReport() {
        if FileManager.default.fileExists(atPath: report.path) {
            NSWorkspace.shared.activateFileViewerSelecting([report])
        }
    }
    func webView(_ webView: WKWebView, decidePolicyFor navigationAction: WKNavigationAction,
                 decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        guard let url = navigationAction.request.url else { decisionHandler(.cancel); return }
        let allowed = (url.isFileURL && url.standardizedFileURL == report.standardizedFileURL) || url.absoluteString == "about:blank"
        decisionHandler(allowed ? .allow : .cancel)
    }
    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }
}

if CommandLine.arguments.contains("--self-check") {
    let report = FileManager.default.homeDirectoryForCurrentUser
        .appendingPathComponent("Developer/ORACLE-MATRIX-GRID/state/control-center.html")
    let ok = FileManager.default.isReadableFile(atPath: report.path)
    print(ok ? "ORACLE Control Center: local report readable" : "ORACLE Control Center: local report unavailable")
    exit(ok ? 0 : 1)
}
let app = NSApplication.shared
let controller = OracleController()
app.delegate = controller
app.setActivationPolicy(.regular)
app.run()

