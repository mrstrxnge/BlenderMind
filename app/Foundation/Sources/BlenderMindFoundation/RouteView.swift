import SwiftUI
import SceneKit

/// Freely orbit the collision model. Animate only controller-confirmed segments.
struct RouteView: NSViewRepresentable {
    struct MapData: Decodable {
        let bounds: [Double]
        let boxes: [[Double]]
    }
    let state: FoundationState
    let mapURL: URL

    final class Coordinator {
        let agent = SCNNode(geometry: SCNCapsule(capRadius: 0.22, height: 1.65))
        let goal = SCNNode(geometry: SCNTorus(ringRadius: 0.42, pipeRadius: 0.05))
        var tick = -1
    }
    func makeCoordinator() -> Coordinator { Coordinator() }

    func makeNSView(context: Context) -> SCNView {
        let view = SCNView()
        let scene = SCNScene()
        view.scene = scene
        view.backgroundColor = NSColor(calibratedWhite: 0.11, alpha: 1)
        view.allowsCameraControl = true
        view.autoenablesDefaultLighting = true
        let root = scene.rootNode
        let c = context.coordinator
        c.agent.geometry?.firstMaterial?.diffuse.contents = NSColor.systemMint
        c.goal.geometry?.firstMaterial?.diffuse.contents = NSColor.systemOrange
        root.addChildNode(c.agent)
        root.addChildNode(c.goal)
        let x = CGFloat(state.pose[0]), z = -CGFloat(state.pose[1])
        let camera = SCNNode()
        camera.camera = SCNCamera()
        camera.camera?.zFar = 1500
        camera.position = SCNVector3(x, 12, z+9)
        camera.look(at: SCNVector3(x, 0, z))
        root.addChildNode(camera)
        view.pointOfView = camera
        view.defaultCameraController.target = SCNVector3(x,0,z)
        if let map = try? FoundationIPC.decode(MapData.self, from: mapURL) {
            let group = SCNNode()
            for b in map.boxes where b.count == 4 && b[2] > b[0] && b[3] > b[1] {
                let box = SCNBox(width: CGFloat(b[2]-b[0]), height: 0.65,
                                 length: CGFloat(b[3]-b[1]), chamferRadius: 0)
                box.firstMaterial?.diffuse.contents = NSColor(calibratedWhite: 0.36, alpha: 1)
                let node = SCNNode(geometry: box)
                node.position = SCNVector3(CGFloat((b[0]+b[2])/2),0.325,-CGFloat((b[1]+b[3])/2))
                group.addChildNode(node)
            }
            root.addChildNode(group.flattenedClone())
            let b = map.bounds
            if b.count == 4 {
                let floor = SCNBox(width: CGFloat(b[1]-b[0]),height: 0.02,
                                   length: CGFloat(b[3]-b[2]),chamferRadius: 0)
                floor.firstMaterial?.diffuse.contents = NSColor(calibratedRed: 0.12,green: 0.19,blue: 0.21,alpha: 1)
                let node = SCNNode(geometry: floor)
                node.position = SCNVector3(CGFloat((b[0]+b[1])/2),-0.01,-CGFloat((b[2]+b[3])/2))
                root.addChildNode(node)
            }
        }
        return view
    }

    func updateNSView(_ view: SCNView, context: Context) {
        let c = context.coordinator
        let goal = state.resident?.target ?? []
        c.goal.isHidden = goal.count != 2
        if goal.count == 2 { c.goal.position = SCNVector3(CGFloat(goal[0]),0.1,-CGFloat(goal[1])) }
        guard state.tick != c.tick else { return }
        let previous = c.tick
        c.tick = state.tick
        c.agent.removeAllActions()
        let path = (state.lastResult?.path ?? []).filter { $0.count >= 2 }
        if previous >= 0, previous + 1 == state.tick, path.count >= 2 {
            c.agent.position = SCNVector3(CGFloat(path[0][0]),0.83,-CGFloat(path[0][1]))
            var actions: [SCNAction] = []
            for (a,b) in zip(path,path.dropFirst()) {
                let duration = hypot(b[0]-a[0],b[1]-a[1])/1.2
                actions.append(.move(to: SCNVector3(CGFloat(b[0]),0.83,-CGFloat(b[1])),duration: duration))
            }
            c.agent.runAction(.sequence(actions))
        } else {
            c.agent.position = SCNVector3(CGFloat(state.pose[0]),0.83,-CGFloat(state.pose[1]))
        }
    }
}
