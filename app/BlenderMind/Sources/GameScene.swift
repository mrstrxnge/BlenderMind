import AppKit
import CoreGraphics
import SceneKit

// MARK: - Datentypen aus world/layout.json und live.json

struct LayoutBlob: Codable {
    struct Prim: Codable {
        let kind: String
        let name: String
        let center: [Double]
        var size: [Double]?
        var radius: Double?
        var height: Double?
        let color: [Double]
        var rot_z_deg: Double?
        var group: String?
    }

    struct Dynamic: Codable {
        struct Door: Codable {
            let hinge: [Double]
            let center: [Double]
            let size: [Double]
            let knob: [Double]
            let color: [Double]
        }

        struct Char: Codable {
            let radius: Double
            let eye_height: Double
            let height: Double
        }

        let balls: [String]
        let spawn: [Double]
        let char: Char
        let door: Door
    }

    let primitives: [Prim]
    let dynamic: Dynamic
}

struct LiveState: Codable {
    struct Ball: Codable {
        let x: Double
        let y: Double
        let z: Double
        let support: String
    }

    let tick: Int
    let x: Double
    let y: Double
    let yaw: Double
    let balls: [String: Ball]
    let held: String?
    let door_open: Bool
    let boredom: Double
    let aktion: String?
    let aktion_bis: Double?
    let pause: Bool?
    let ts: Double?
}

/// 2D-Hindernis in Blender-Koordinaten (x ost, y nord).
struct Obstacle {
    let isBox: Bool
    let x0: Double
    let x1: Double
    let y0: Double
    let y1: Double
    let r: Double

    static func box(_ x0: Double, _ x1: Double, _ y0: Double, _ y1: Double) -> Obstacle {
        Obstacle(isBox: true, x0: x0, x1: x1, y0: y0, y1: y1, r: 0)
    }

    static func circle(_ cx: Double, _ cy: Double, _ r: Double) -> Obstacle {
        Obstacle(isBox: false, x0: cx, x1: cx, y0: cy, y1: cy, r: r)
    }
}

// MARK: - Szene: der Hof als SceneKit-Game-Fenster + Beobachter-Charakter (WASD)

/// Baut die Welt aus world/layout.json und spiegelt den Live-Zustand (live.json) in die Szene.
/// Abbildung Blender → SceneKit: (x, y, z) → (x, z, −y); Blick eulerAngles.y = −yaw.
/// Der Beobachter ist ein zweiter Charakter (orange), der mit WASD frei herumläuft;
/// die Kamera kreist per Maus-Drag um ihn (Scrollen = Zoom).
final class SceneController: NSObject, ObservableObject, SCNSceneRendererDelegate {
    let scene = SCNScene()
    private(set) var cameraNode: SCNNode?
    private var charNode = SCNNode()
    private var doorNode: SCNNode?
    private var ballNodes: [String: SCNNode] = [:]
    private var loaded = false

    // Beobachter-Charakter
    let playerNode = SCNNode()
    private(set) var playerPos = SIMD2<Double>(2.0, -7.0)   // Blender-Koordinaten (x, y)
    private(set) var playerYaw = 0.0
    private var obstacles: [Obstacle] = []
    private var doorObstacle: Obstacle?
    private var doorOpen = false
    // First-Person-Kamera: Yaw-Knoten (Kopf) → Pitch-Knoten → Kamera. Kein Roll möglich.
    private var camYawNode: SCNNode?
    private var camPitchNode: SCNNode?
    private var camYaw = 0.0          // 0 = Norden, 90 = Osten
    private var camPitch = -5.0       // + = nach oben, − = nach unten
    private let lookSensitivity = 0.15
    private(set) var lookMode = false // Maus-Blick aktiv (Cursor unsichtbar + entkoppelt)
    private var savedCursor = CGPoint.zero
    // Render-Bedarf: nur zeichnen, wenn sich etwas bewegt (das Wesen läuft oder der Spieler tippt/schaut)
    // → SceneKit verbrennt nicht permanent GPU, llama-server bekommt die volle Metal-Leistung.
    private var beingActiveUntil = 0.0
    private var recentInputUntil = 0.0
    private var pressedKeys = Set<String>()
    private var keyMonitor: Any?
    private var moveTimer: Timer?
    private let playerRadius = 0.3
    private let playerSpeed = 2.8

    @Published var fps: Double = 0
    weak var view: SCNView?
    private let fpsLock = NSLock()
    private var frameCount = 0
    private var fpsWindowStart = CFAbsoluteTimeGetCurrent()

    deinit {
        if let m = keyMonitor { NSEvent.removeMonitor(m) }
        moveTimer?.invalidate()
    }

    func load(layoutURL: URL) {
        guard !loaded, let data = try? Data(contentsOf: layoutURL),
              let blob = try? JSONDecoder().decode(LayoutBlob.self, from: data) else { return }
        loaded = true

        scene.background.contents = NSColor(calibratedRed: 0.55, green: 0.72, blue: 0.95, alpha: 1)

        // Licht: Sonne + Ambient
        let sun = SCNNode()
        sun.light = SCNLight()
        sun.light?.type = .directional
        sun.light?.castsShadow = true
        sun.light?.shadowRadius = 2
        sun.light?.shadowColor = NSColor(white: 0, alpha: 0.35)
        sun.light?.intensity = 1100
        sun.eulerAngles = SCNVector3(-CGFloat.pi / 3, -CGFloat.pi / 5, 0)
        scene.rootNode.addChildNode(sun)

        let ambient = SCNNode()
        ambient.light = SCNLight()
        ambient.light?.type = .ambient
        ambient.light?.intensity = 380
        ambient.light?.color = NSColor(calibratedWhite: 0.92, alpha: 1)
        scene.rootNode.addChildNode(ambient)

        for p in blob.primitives {
            let node = makeNode(p)
            let c = p.center
            node.position = SCNVector3(CGFloat(c[0]), CGFloat(c[2]), CGFloat(-c[1]))
            if let rz = p.rot_z_deg {
                node.eulerAngles.y = CGFloat(rz * .pi / 180.0)
            }
            if p.group == "char" {
                charNode.addChildNode(node)
            } else {
                scene.rootNode.addChildNode(node)
                if blob.dynamic.balls.contains(p.name) {
                    ballNodes[p.name] = node
                }
            }
        }

        // Tür: Knoten am Scharnier; Blatt um +Breite/2 in x versetzt, öffnet um +90° um y.
        let d = blob.dynamic.door
        let door = SCNNode()
        door.position = SCNVector3(CGFloat(d.hinge[0]), CGFloat(d.hinge[2]), CGFloat(-d.hinge[1]))
        let leafGeo = SCNBox(width: CGFloat(d.size[0]), height: CGFloat(d.size[2]), length: CGFloat(d.size[1]), chamferRadius: 0)
        leafGeo.firstMaterial?.diffuse.contents = color(d.color)
        leafGeo.firstMaterial?.roughness.contents = 0.7
        let leaf = SCNNode(geometry: leafGeo)
        leaf.position = SCNVector3(CGFloat(d.size[0] / 2.0), 0, 0)
        door.addChildNode(leaf)
        let knob = SCNNode(geometry: SCNSphere(radius: 0.05))
        knob.geometry?.firstMaterial?.diffuse.contents = NSColor(calibratedWhite: 0.05, alpha: 1)
        knob.position = SCNVector3(CGFloat(d.knob[0]), CGFloat(d.knob[2]), CGFloat(-d.knob[1]))
        leaf.addChildNode(knob)
        scene.rootNode.addChildNode(door)
        doorNode = door

        charNode.name = "char_root"
        scene.rootNode.addChildNode(charNode)

        buildObstacles(blob)
        buildPlayerNode()

        // First-Person-Kamera-Rig: yawNode (Augenhöhe) → pitchNode → Kamera
        let yawNode = SCNNode()
        scene.rootNode.addChildNode(yawNode)
        camYawNode = yawNode
        let pitchNode = SCNNode()
        yawNode.addChildNode(pitchNode)
        camPitchNode = pitchNode
        let cam = SCNNode()
        cam.camera = SCNCamera()
        cam.camera?.fieldOfView = 75
        cam.camera?.zNear = 0.05
        cam.camera?.zFar = 250
        pitchNode.addChildNode(cam)
        cameraNode = cam
        updateCamera()
        startMovement()
    }

    private func color(_ c: [Double]) -> NSColor {
        func v(_ i: Int) -> CGFloat { i < c.count ? CGFloat(c[i]) : 0.5 }
        return NSColor(calibratedRed: v(0), green: v(1), blue: v(2), alpha: 1)
    }

    private func makeNode(_ p: LayoutBlob.Prim) -> SCNNode {
        let geo: SCNGeometry
        switch p.kind {
        case "box":
            let s = p.size ?? [1, 1, 1]
            geo = SCNBox(width: CGFloat(s[0]), height: CGFloat(s[2]), length: CGFloat(s[1]), chamferRadius: 0)
        case "sphere":
            geo = SCNSphere(radius: CGFloat(p.radius ?? 0.1))
        default:
            geo = SCNCylinder(radius: CGFloat(p.radius ?? 0.1), height: CGFloat(p.height ?? 1))
        }
        let mat = SCNMaterial()
        mat.diffuse.contents = color(p.color)
        mat.roughness.contents = 0.8
        geo.materials = [mat]
        let node = SCNNode(geometry: geo)
        node.name = p.name
        return node
    }

    // MARK: - Beobachter-Charakter (WASD)

    private func buildObstacles(_ blob: LayoutBlob) {
        obstacles = []
        for p in blob.primitives {
            if p.group == "char" || p.name == "floor" || p.name == "path" { continue }
            let c = p.center
            if p.kind == "box", let s = p.size, min(s[0], s[1]) >= 0.3, c[2] + s[2] / 2 > 0.4 {
                obstacles.append(.box(c[0] - s[0] / 2, c[0] + s[0] / 2, c[1] - s[1] / 2, c[1] + s[1] / 2))
            } else if p.kind == "cylinder", p.name == "tree_trunk" {
                obstacles.append(.circle(c[0], c[1], p.radius ?? 0.35))
            }
        }
        let d = blob.dynamic.door
        doorObstacle = .box(d.hinge[0], d.hinge[0] + d.size[0], d.hinge[1] - 0.15, d.hinge[1] + 0.15)
    }

    private func buildPlayerNode() {
        let orange = NSColor(calibratedRed: 1.0, green: 0.52, blue: 0.08, alpha: 1)
        let bodyMat = SCNMaterial()
        bodyMat.diffuse.contents = orange
        bodyMat.roughness.contents = 0.55

        let capsule = SCNCapsule(capRadius: 0.26, height: 1.7)
        capsule.materials = [bodyMat]
        let body = SCNNode(geometry: capsule)
        body.position = SCNVector3(0, 0.85, 0)
        playerNode.addChildNode(body)

        let headGeo = SCNSphere(radius: 0.2)
        headGeo.materials = [bodyMat]
        let head = SCNNode(geometry: headGeo)
        head.position = SCNVector3(0, 1.5, 0)
        playerNode.addChildNode(head)

        let eyeMat = SCNMaterial()
        eyeMat.diffuse.contents = NSColor(calibratedWhite: 0.05, alpha: 1)
        for sx in [-0.07, 0.07] {
            let e = SCNNode(geometry: SCNSphere(radius: 0.035))
            e.geometry?.materials = [eyeMat]
            e.position = SCNVector3(sx, 1.53, -0.19)
            playerNode.addChildNode(e)
        }
        playerNode.name = "observer_root"
        playerNode.position = SCNVector3(playerPos.x, 0, -playerPos.y)
        playerNode.isHidden = true      // First Person: die Kamera IST der Beobachter (Augenhöhe)
        scene.rootNode.addChildNode(playerNode)
    }

    private func blocked(_ x: Double, _ y: Double) -> Bool {
        var all = obstacles
        if let d = doorObstacle, !doorOpen { all.append(d) }
        for o in all {
            if o.isBox {
                let nx = min(max(x, o.x0), o.x1)
                let ny = min(max(y, o.y0), o.y1)
                if hypot(x - nx, y - ny) < playerRadius - 1e-9 { return true }
            } else if hypot(x - o.x0, y - o.y0) < playerRadius + o.r - 1e-9 {
                return true
            }
        }
        return false
    }

    /// First-Person: Yaw am Kopf-Knoten, Pitch am Kamera-Knoten → Horizont bleibt immer gerade.
    private func updateCamera() {
        camYawNode?.position = SCNVector3(playerPos.x, 1.6, -playerPos.y)
        camYawNode?.eulerAngles = SCNVector3(0, CGFloat(-camYaw * .pi / 180.0), 0)
        camPitchNode?.eulerAngles = SCNVector3(CGFloat(camPitch * .pi / 180.0), 0, 0)
    }

    /// Maus-Bewegung (ohne Klicken, Cursor ist entkoppelt): rechts = Blick nach rechts, oben = hoch.
    func look(dx: Double, dy: Double) {
        recentInputUntil = Date().timeIntervalSince1970 + 0.3
        camYaw += dx * lookSensitivity
        if camYaw > 180 { camYaw -= 360 }
        if camYaw < -180 { camYaw += 360 }
        camPitch = min(75, max(-75, camPitch - dy * lookSensitivity))
        updateCamera()
    }

    var isTyping: Bool { NSApp.keyWindow?.firstResponder is NSTextView }

    /// Maus-Blick an (Apple-Referenz „Cursor Confinement (Mouse-Look)"):
    /// Cursor vom Zeiger entkoppeln, verstecken, in die Fenstermitte setzen.
    func enterLookMode() {
        guard !lookMode, !isTyping, let view, let window = view.window, window.isKeyWindow else { return }
        lookMode = true
        let nsPos = NSEvent.mouseLocation
        let h = NSScreen.main?.frame.height ?? 0
        savedCursor = CGPoint(x: nsPos.x, y: h - nsPos.y)        // NSEvent: unten-links, CGWarp: oben-links
        CGAssociateMouseAndMouseCursorPosition(0)
        CGDisplayHideCursor(CGMainDisplayID())
        let f = window.frame
        CGWarpMouseCursorPosition(CGPoint(x: f.midX, y: h - f.midY))
        pressedKeys.removeAll()
    }

    /// Maus-Blick aus: Cursor wieder verbinden, an alte Stelle zurück, sichtbar machen.
    func exitLookMode() {
        guard lookMode else { return }
        lookMode = false
        CGAssociateMouseAndMouseCursorPosition(1)
        CGWarpMouseCursorPosition(savedCursor)
        CGDisplayShowCursor(CGMainDisplayID())
        pressedKeys.removeAll()
    }

    @objc private func appDidBecomeActive() {
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.3) { [weak self] in
            guard let self, let w = self.view?.window, w.isKeyWindow, !self.isTyping else { return }
            self.enterLookMode()
        }
    }

    @objc private func appWillResignActive() { exitLookMode() }

    private func startMovement() {
        let t = Timer(timeInterval: 1.0 / 60.0, repeats: true) { [weak self] _ in self?.stepMovement() }
        RunLoop.main.add(t, forMode: .common)
        moveTimer = t
        if keyMonitor == nil {
            keyMonitor = NSEvent.addLocalMonitorForEvents(matching: [.keyDown, .keyUp, .mouseMoved]) { [weak self] ev in
                guard let self else { return ev }
                // Esc: Maus wieder frei (für Buttons/Chat); Klick ins 3D-Bild holt den Maus-Blick zurück.
                if ev.type == .keyDown && ev.keyCode == 53 {
                    self.exitLookMode()
                    return nil
                }
                // Chat-Eingabe (Textfeld) hat Vorrang: dort tippen darf W/A/S/D schreiben.
                if self.isTyping {
                    self.exitLookMode()
                    self.pressedKeys.removeAll()
                    return ev
                }
                if ev.type == .mouseMoved {
                    if self.lookMode {
                        self.look(dx: Double(ev.deltaX), dy: Double(ev.deltaY))
                        return nil
                    }
                    return ev
                }
                if ev.modifierFlags.contains(.command) || ev.modifierFlags.contains(.option) || ev.modifierFlags.contains(.control) {
                    return ev
                }
                guard let ch = ev.charactersIgnoringModifiers?.lowercased(), ["w", "a", "s", "d"].contains(ch) else {
                    return ev
                }
                if ev.type == .keyDown {
                    self.pressedKeys.insert(ch)
                } else {
                    self.pressedKeys.remove(ch)
                }
                return nil
            }
        }
        NotificationCenter.default.addObserver(self, selector: #selector(appDidBecomeActive),
                                               name: NSApplication.didBecomeActiveNotification, object: nil)
        NotificationCenter.default.addObserver(self, selector: #selector(appWillResignActive),
                                               name: NSApplication.willResignActiveNotification, object: nil)
    }

    private func stepMovement() {
        let dt = 1.0 / 60.0
        var f = 0.0, s = 0.0
        if pressedKeys.contains("w") { f += 1 }
        if pressedKeys.contains("s") { f -= 1 }
        if pressedKeys.contains("d") { s += 1 }
        if pressedKeys.contains("a") { s -= 1 }
        if f != 0 || s != 0 {
            recentInputUntil = Date().timeIntervalSince1970 + 0.3
            // Blickrichtung des Beobachters auf dem Boden (Blender-Koordinaten x ost, y nord)
            let rad = camYaw * .pi / 180.0
            let fx = sin(rad), fy = cos(rad)     // vorwärts (wobei die Kamera schaut)
            let rx = fy, ry = -fx                // rechts
            var mx = f * fx + s * rx
            var my = f * fy + s * ry
            let len = (mx * mx + my * my).squareRoot()
            if len > 0 {
                mx /= len
                my /= len
            }
            let step = playerSpeed * dt
            let nx = playerPos.x + mx * step
            let ny = playerPos.y + my * step
            if !blocked(nx, ny) {
                playerPos = SIMD2(nx, ny)
            } else if !blocked(nx, playerPos.y) {
                playerPos.x = nx
            } else if !blocked(playerPos.x, ny) {
                playerPos.y = ny
            }
            playerYaw = camYaw                 // Beobachter blickt, wohin die Kamera schaut
        }
        playerNode.position = SCNVector3(playerPos.x, 0, -playerPos.y)
        playerNode.eulerAngles.y = CGFloat(-playerYaw * .pi / 180.0)
        updateCamera()
        // isPlaying nur an, solange Bewegung läuft (Wesen unterwegs oder Eingabe frisch)
        if let v = view {
            let needed = Date().timeIntervalSince1970 < max(beingActiveUntil, recentInputUntil)
            if v.isPlaying != needed { v.isPlaying = needed }
        }
    }

    // MARK: - Live-Zustand übernehmen

    /// Live-Zustand in die Szene übernehmen (0,1 s Überblendung → flüssige Bewegung).
    func apply(_ live: LiveState) {
        if let end = live.aktion_bis, end > 0, (live.pause ?? false) == false {
            beingActiveUntil = max(beingActiveUntil, end + 0.4)   // Aktion läuft noch: Szene soll rendern
        }
        SCNTransaction.begin()
        SCNTransaction.animationDuration = 0.12
        charNode.position = SCNVector3(CGFloat(live.x), 0, CGFloat(-live.y))
        charNode.eulerAngles.y = CGFloat(-live.yaw * .pi / 180.0)
        let a = live.yaw * .pi / 180.0
        for (name, b) in live.balls {
            guard let node = ballNodes[name] else { continue }
            if b.support == "held" {
                node.position = SCNVector3(CGFloat(live.x + sin(a) * 0.35), 0.95, CGFloat(-(live.y + cos(a) * 0.35)))
            } else {
                node.position = SCNVector3(CGFloat(b.x), CGFloat(b.z), CGFloat(-b.y))
            }
        }
        doorNode?.eulerAngles.y = live.door_open ? CGFloat.pi / 2 : 0
        doorOpen = live.door_open
        SCNTransaction.commit()
    }

    // MARK: fps-Zähler (SceneKit ruft das im Render-Thread auf)

    func renderer(_ renderer: SCNSceneRenderer, updateAtTime time: TimeInterval) {
        fpsLock.lock()
        frameCount += 1
        let now = CFAbsoluteTimeGetCurrent()
        var measured = 0.0
        if now - fpsWindowStart >= 0.5 {
            measured = Double(frameCount) / (now - fpsWindowStart)
            frameCount = 0
            fpsWindowStart = now
        }
        fpsLock.unlock()
        if measured > 0 {
            DispatchQueue.main.async { [weak self] in self?.fps = measured }
        }
    }
}
