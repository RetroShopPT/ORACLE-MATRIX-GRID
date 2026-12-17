import SwiftUI
import AppKit

struct Reply: Decodable {
    var models: [String]?; var projects: [String]?; var eligible: Bool?
    var reasons: [String]?; var interactiveEligible: Bool?; var interactiveReasons: [String]?; var freeGiB: Double?; var answer: String?
    var generated: Bool?; var deterministic: Bool?; var error: String?
}
struct Request: Encodable {
    var action: String; var mode: String? = nil; var choice: String? = nil; var question: String? = nil; var prior: [String]? = nil
}
enum Bridge {
    static func run(_ req: Request) throws -> Reply {
        guard let py = Bundle.main.object(forInfoDictionaryKey:"OraclePython") as? String,
              let bridge = Bundle.main.object(forInfoDictionaryKey:"OracleBridge") as? String,
              let runtime = Bundle.main.object(forInfoDictionaryKey:"OracleRuntime") as? String else { throw CocoaError(.fileNoSuchFile) }
        let proc = Process(), input = Pipe(), output = Pipe()
        proc.executableURL = URL(fileURLWithPath:py)
        proc.arguments = ["-B",bridge,"--runtime",runtime]
        proc.standardInput = input; proc.standardOutput = output; proc.standardError = FileHandle.nullDevice
        // Prompt sent through stdin; no command interpreter, no API or external calls.
        let data = try JSONEncoder().encode(req)
        try proc.run()
        input.fileHandleForWriting.write(data); try input.fileHandleForWriting.close()
        let result=output.fileHandleForReading.readDataToEndOfFile()
        proc.waitUntilExit()
        guard proc.terminationStatus==0, result.count<131072 else { throw CocoaError(.fileReadCorruptFile) }
        return try JSONDecoder().decode(Reply.self,from:result)
    }
}
struct Message: Identifiable {
    let id=UUID(); let user:Bool; let title:String; let body:String
}
let canvas=Color(red:0.065,green:0.075,blue:0.115)
let rail=Color(red:0.105,green:0.12,blue:0.17)
let panel=Color(red:0.145,green:0.17,blue:0.23)
let pink=Color(red:1,green:0.43,blue:0.68)
let cyan=Color(red:0.31,green:0.85,blue:0.94)
let muted=Color(red:0.68,green:0.73,blue:0.82)
enum ComposerKeyAction {
    case send, newline, ignore, system
    static func resolve(keyCode: UInt16, modifiers: NSEvent.ModifierFlags, marked: Bool, repeated: Bool) -> Self {
        guard keyCode == 36 || keyCode == 76, !marked else { return .system }
        let relevant = modifiers.intersection([.shift,.control,.option,.command])
        if relevant == .shift { return .newline }
        if relevant.isEmpty || relevant == .command { return repeated ? .ignore : .send }
        return .system
    }
    static func selfCheck() {
        precondition(resolve(keyCode:36,modifiers:[],marked:false,repeated:false) == .send)
        precondition(resolve(keyCode:76,modifiers:[],marked:false,repeated:false) == .send)
        precondition(resolve(keyCode:36,modifiers:.shift,marked:false,repeated:false) == .newline)
        precondition(resolve(keyCode:36,modifiers:.command,marked:false,repeated:false) == .send)
        precondition(resolve(keyCode:36,modifiers:[],marked:true,repeated:false) == .system)
        precondition(resolve(keyCode:36,modifiers:[],marked:false,repeated:true) == .ignore)
        precondition(resolve(keyCode:0,modifiers:[],marked:false,repeated:false) == .system)
        print("PASS: composer Return, keypad Enter, Shift-Return, Command-Return, IME, repeat and ordinary keys")
    }
}
final class StudioInputTextView: NSTextView {
    var submit: (() -> Void)?
    override func keyDown(with event: NSEvent) {
        switch ComposerKeyAction.resolve(keyCode:event.keyCode,modifiers:event.modifierFlags,marked:hasMarkedText(),repeated:event.isARepeat) {
        case .send: if isEditable { submit?() }
        case .newline: if isEditable { insertNewline(nil) }
        case .ignore: break
        case .system: super.keyDown(with:event)
        }
    }
}
struct StudioComposer: NSViewRepresentable {
    @Binding var text: String
    let busy: Bool
    let submit: () -> Void
    final class Coordinator: NSObject, NSTextViewDelegate {
        var parent: StudioComposer
        init(_ parent: StudioComposer) { self.parent=parent }
        func textDidChange(_ notification: Notification) {
            guard let editor=notification.object as? NSTextView else {return}
            parent.text=editor.string
        }
    }
    func makeCoordinator() -> Coordinator { Coordinator(self) }
    func makeNSView(context: Context) -> NSScrollView {
        let scroll=NSScrollView()
        scroll.drawsBackground=false;scroll.hasVerticalScroller=true;scroll.autohidesScrollers=true
        let editor=StudioInputTextView(frame:NSRect(x:0,y:0,width:400,height:70))
        editor.isRichText=false;editor.allowsUndo=true;editor.drawsBackground=false
        editor.font=NSFont.systemFont(ofSize:15);editor.textColor=NSColor.white
        editor.insertionPointColor=NSColor(red:0.31,green:0.85,blue:0.94,alpha:1)
        editor.textContainerInset=NSSize(width:8,height:8)
        editor.isVerticallyResizable=true;editor.isHorizontallyResizable=false
        editor.autoresizingMask=[.width]
        editor.textContainer?.widthTracksTextView=true
        editor.textContainer?.containerSize=NSSize(width:400,height:CGFloat.greatestFiniteMagnitude)
        editor.setAccessibilityLabel("Pergunta")
        editor.isAutomaticQuoteSubstitutionEnabled=false;editor.isAutomaticDashSubstitutionEnabled=false
        editor.delegate=context.coordinator;editor.string=text
        scroll.documentView=editor
        return scroll
    }
    func updateNSView(_ scroll:NSScrollView,context:Context) {
        context.coordinator.parent=self
        guard let editor=scroll.documentView as? StudioInputTextView else{return}
        if editor.string != text && !editor.hasMarkedText() {editor.string=text}
        editor.submit=submit;editor.isEditable = !busy
    }
}
struct StudioChat: View {
    @State private var mode="Chat MLX"
    @State private var choice=""
    @State private var question=""
    @State private var models:[String]=[]
    @State private var projects:[String]=[]
    @State private var messages:[Message]=[]
    @State private var status="A observar o ORACLE…"
    @State private var reason=""
    @State private var disk="—"
    @State private var ready=false
    @State private var smallReady=false
    @State private var smallReason=""
    @State private var busy=false
    @State private var prior:[String]?=nil
    @State private var lastAnswer=""
    var options:[String] { mode=="Pesquisa RAG" ? projects : models }
    var limit:Int { mode=="Pesquisa RAG" ? 350 : 700 }
    var general:Bool { choice=="Qwen3-0.6B-4bit" }
    var selectedReady:Bool { general ? smallReady : ready }
    var selectedReason:String { general ? smallReason : reason }
    var body: some View {
        HStack(spacing:0) {
            sidebar.frame(width:258)
            Rectangle().fill(cyan.opacity(0.18)).frame(width:1)
            VStack(alignment:.leading,spacing:16) {
                HStack(alignment:.center) {
                    VStack(alignment:.leading,spacing:4) {
                        Text(mode=="Pesquisa RAG" ? "Conhecimento local" : (general ? "Chat geral" : "Chat neuronal")).font(.system(size:29,weight:.bold,design:.rounded))
                        Text(mode=="Pesquisa RAG" ? "Consulta evidências do índice técnico." : (general ? "Conversa generalista · Qwen3 local com proteção adaptativa." : "Geração MLX experimental, inteiramente local.")).foregroundStyle(muted).font(.subheadline)
                    }
                    Spacer()
                    Label("LOCAL",systemImage:"lock.shield.fill").font(.system(size:12,weight:.semibold,design:.monospaced)).foregroundStyle(cyan)
                    Button(action:refresh) { Image(systemName:"arrow.clockwise") }.help("Atualizar estado").disabled(busy)
                }
                HStack {
                    Label(mode=="Pesquisa RAG" ? "Projeto" : "Modelo",systemImage:mode=="Pesquisa RAG" ? "folder":"cpu").foregroundStyle(cyan)
                    Picker("",selection:$choice) { Text("Selecionar").tag(""); ForEach(options,id:\.self) { Text($0).tag($0) } }.labelsHidden().disabled(busy)
                    Spacer()
                    Button("Nova conversa",action:clear).disabled(busy)
                }.padding(12).background(panel,in:RoundedRectangle(cornerRadius:12))
                ScrollViewReader { reader in
                    ScrollView {
                        VStack(alignment:.leading,spacing:14) {
                            if messages.isEmpty {
                                VStack(alignment:.leading,spacing:12) {
                                    HStack {
                                        Image(nsImage:NSApp.applicationIconImage).resizable().frame(width:72,height:72)
                                        VStack(alignment:.leading,spacing:4) { Text("Como posso ajudar?").font(.system(size:24,weight:.semibold,design:.rounded));Text("Escolhe um projeto ou modelo local.").foregroundStyle(muted) }
                                    }
                                    HStack {
                                        Button("MATRIX GRID") { question="Como funciona o MATRIX GRID?" }
                                        Button("Otimização ARM64") { question="Como otimizar código ARM64?" }
                                        Button("Gestão de recursos") { question="Como funciona a proteção de recursos?" }
                                    }.buttonStyle(.bordered)
                                }.padding(24).frame(maxWidth:.infinity,alignment:.leading).background(LinearGradient(colors:[panel,rail],startPoint:.topLeading,endPoint:.bottomTrailing),in:RoundedRectangle(cornerRadius:16))
                            }
                            ForEach(messages) { m in
                                HStack(alignment:.top,spacing:12) {
                                    Image(systemName:m.user ? "person.crop.circle.fill":"sparkle").font(.title2).foregroundStyle(m.user ? cyan:pink).frame(width:34)
                                    VStack(alignment:.leading,spacing:9) {
                                        Text(m.title).font(.system(size:12,weight:.bold,design:.monospaced)).foregroundStyle(m.user ? cyan:pink)
                                        Text(m.body).textSelection(.enabled).font(.system(size:15)).lineSpacing(5).frame(maxWidth:.infinity,alignment:.leading)
                                    }
                                }.padding(16).background(m.user ? panel:rail,in:RoundedRectangle(cornerRadius:12)).id(m.id)
                            }
                            if busy { HStack { ProgressView().controlSize(.small); Text(status).foregroundStyle(muted) }.padding(12) }
                            Color.clear.frame(height:1).id("end")
                        }.padding(16)
                    }.background(rail.opacity(0.55),in:RoundedRectangle(cornerRadius:16))
                    .onChange(of:messages.count) { reader.scrollTo("end",anchor:.bottom) }
                }
                VStack(alignment:.leading,spacing:8) {
                    StudioComposer(text:$question,busy:busy,submit:send).frame(minHeight:60,maxHeight:100).padding(5)
                    HStack {
                        Text("\(question.count)/\(limit)").font(.caption.monospacedDigit()).foregroundStyle(question.count>limit ? .orange:muted)
                        Text("Enter envia · ⇧ Enter nova linha").font(.caption).foregroundStyle(muted)
                        Spacer()
                        Button { NSPasteboard.general.clearContents(); NSPasteboard.general.setString(lastAnswer,forType:.string) } label: { Label("Copiar resposta",systemImage:"doc.on.doc") }.disabled(lastAnswer.isEmpty)
                        Button(action:send) { Label("Enviar",systemImage:"arrow.up.circle.fill").fontWeight(.semibold) }.buttonStyle(.borderedProminent).tint(pink).keyboardShortcut(.return,modifiers:.command).disabled(busy || choice.isEmpty || question.trimmingCharacters(in:.whitespacesAndNewlines).isEmpty || question.count>limit)
                    }
                }.padding(12).background(panel,in:RoundedRectangle(cornerRadius:14)).overlay(RoundedRectangle(cornerRadius:14).strokeBorder(pink.opacity(0.34),lineWidth:1))
                Text(status).font(.caption).foregroundStyle(muted).lineLimit(2)
            }.padding(24).frame(maxWidth:.infinity,maxHeight:.infinity)
        }.background(canvas).foregroundStyle(.white).preferredColorScheme(.dark).frame(minWidth:1000,minHeight:720).task { refresh() }
    }
    var sidebar:some View {
        VStack(alignment:.leading,spacing:16) {
            HStack(spacing:8) {
                Image(nsImage:NSApp.applicationIconImage).resizable().frame(width:53,height:53)
                VStack(alignment:.leading,spacing:2) { Text("ORACLE").font(.system(size:26,weight:.black,design:.rounded)).foregroundStyle(pink);Text("CHAT STUDIO").font(.system(size:11,weight:.semibold,design:.monospaced)).foregroundStyle(cyan) }
            }
            LinearGradient(colors:[pink,.purple,cyan],startPoint:.leading,endPoint:.trailing).frame(height:3).clipShape(Capsule())
            Text("INTELIGÊNCIA LOCAL").font(.caption.weight(.semibold)).foregroundStyle(muted)
            ForEach(["Pesquisa RAG","Chat MLX"],id:\.self) { m in
                Button { mode=m; choice=options.first ?? ""; prior=nil } label: {
                    HStack { Image(systemName:m=="Pesquisa RAG" ? "books.vertical":"sparkles"); Text(m=="Chat MLX" ? "Chat local" : m).fontWeight(.medium);Spacer(); if mode==m { Image(systemName:"chevron.right") } }.padding(12).frame(maxWidth:.infinity).foregroundStyle(mode==m ? pink:.white).background(mode==m ? pink.opacity(0.12):panel,in:RoundedRectangle(cornerRadius:10))
                }.buttonStyle(.plain).disabled(busy)
            }
            Divider()
            Text("RECURSOS DO MAC").font(.caption.weight(.semibold)).foregroundStyle(muted)
            metric("Disco livre",disk,cyan)
            metric("Projetos / modelos","\(projects.count) / \(models.count)",cyan)
            metric("Chat leve",smallReady ? "Disponível":"Em espera",smallReady ? cyan:pink)
            metric("Trabalho pesado",ready ? "Disponível":"Bloqueado",ready ? cyan:pink)
            if !selectedReason.isEmpty && mode=="Chat MLX" { Text(selectedReason).font(.caption).foregroundStyle(muted).lineLimit(4) }
            Spacer()
            Label("Sessão privada e local",systemImage:"shield.lefthalf.filled").font(.caption).foregroundStyle(cyan)
        }.padding(20).frame(maxHeight:.infinity,alignment:.topLeading).background(rail)
    }
    func metric(_ label:String,_ value:String,_ color:Color)->some View {
        VStack(alignment:.leading,spacing:5) { Text(label).font(.caption).foregroundStyle(muted);Text(value).font(.system(size:19,weight:.semibold,design:.rounded)).foregroundStyle(color) }.frame(maxWidth:.infinity,alignment:.leading).padding(12).background(panel,in:RoundedRectangle(cornerRadius:11))
    }
    func clear() { messages=[];prior=nil;lastAnswer="";status="Nova conversa" }
    func refresh() {
        guard !busy else{return};busy=true;status="A verificar recursos e modelos…"
        DispatchQueue.global(qos:.utility).async {
            let r=try? Bridge.run(Request(action:"status"))
            DispatchQueue.main.async {
                busy=false
                guard let r else { status="Backend ORACLE indisponível.";return }
                if let error=r.error { status=error;return }
                models=(r.models ?? []).sorted { a,b in
                    if a==b { return false }
                    if a=="Qwen3-0.6B-4bit" { return true }
                    if b=="Qwen3-0.6B-4bit" { return false }
                    return a<b
                };projects=r.projects ?? [];ready=r.eligible ?? false
                smallReady=r.interactiveEligible ?? false;smallReason=(r.interactiveReasons ?? []).joined(separator:" · ")
                reason=(r.reasons ?? []).joined(separator:" · ");disk=r.freeGiB.map { String(format:"%.1f GiB",$0) } ?? "—"
                if !options.contains(choice) { choice=options.first ?? "" }
                status="Estado local atualizado."
            }
        }
    }
    func send() {
        let q=question.trimmingCharacters(in:.whitespacesAndNewlines)
        guard !busy,!q.isEmpty,q.count<=limit,!choice.isEmpty else{return}
        let currentMode=mode
        let req=Request(action:"ask",mode:mode,choice:choice,question:q,prior:prior)
        messages.append(Message(user:true,title:"TU",body:q));question="";busy=true;status="A consultar OLIE…"
        DispatchQueue.global(qos:.utility).async {
            let r=try? Bridge.run(req)
            DispatchQueue.main.async {
                busy=false
                let result=r?.answer ?? r?.error ?? "Não foi possível contactar o backend."
                messages.append(Message(user:false,title:r?.generated==true ? "ORACLE · MLX":"ORACLE",body:result));lastAnswer=result
                if currentMode=="Chat MLX" && (r?.generated==true || r?.deterministic==true) { prior=Array(((prior ?? []) + [String(q.suffix(300)),String(result.suffix(220))]).suffix(6)) }
                status=r?.generated==true ? "Resposta local experimental.": "Consulta concluída; lê o estado ou a evidência apresentada."
            }
        }
    }
}
@main struct OracleNativeChatApp: App {
    init() {
        if CommandLine.arguments.contains("--self-check") {
            ComposerKeyAction.selfCheck()
            do { let r=try Bridge.run(Request(action:"status"));guard r.error==nil else { print("FAIL: \(r.error!)");exit(1) };print("PASS: native bridge; models=\(r.models?.count ?? 0), projects=\(r.projects?.count ?? 0), generationEligible=\(r.eligible ?? false)");exit(0) }
            catch { print("FAIL: \(error)");exit(1) }
        }
    }
    var body: some Scene { WindowGroup("ORACLE Chat Studio") { StudioChat() }.defaultSize(width:1240,height:820) }
}
