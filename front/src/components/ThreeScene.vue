<!-- src/components/ThreeScene.vue -->
<template>
  <div ref="threeContainer" class="three-container">
    <p v-if="!modelPath && !currentModel" class="placeholder-message">请在左侧导航栏选择功能并生成模型。</p>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted, watch } from 'vue';
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

// 定义 props
const props = defineProps({
  modelPath: { // 用于指定 .glb 文件的路径
    type: String,
    default: '' // 默认不加载模型
  },
  rotationSpeed: { // 模型的旋转速度
    type: Number,
    default: 0.005
  },
  enableRotation: { // 是否启用模型自动旋转
    type: Boolean,
    default: true
  },
  modelScale: { // 模型的额外缩放比例 (在自动适应视图的基础上)
    type: Number,
    default: 1.0 // 默认不进行额外缩放
  },
  modelColor: { // 模型的统一颜色 (例如: '#ff0000' 或 'red')。设置为 null 或空字符串可恢复原始颜色。
    type: String,
    default: null // 默认不修改模型颜色，保留模型自带颜色
  }
});

const threeContainer = ref(null); // 用于挂载 Three.js 渲染器的 DOM 元素

let scene, camera, renderer, currentModel, animationFrameId;
const originalMaterials = new Map(); // 用于存储模型的原始材质，以便恢复

const initThree = () => {
  // 1. 场景 (Scene)
  scene = new THREE.Scene();
  scene.background = new THREE.Color(0xf0f0f0); // 设置背景颜色

  // 2. 摄像机 (Camera)
  // 使用容器的实际宽高比
  camera = new THREE.PerspectiveCamera(
    75,
    threeContainer.value.clientWidth / threeContainer.value.clientHeight,
    0.1,
    1000
  );
  camera.position.z = 5; // 初始相机位置 (会被 loadModel 覆盖)

  // 3. 渲染器 (Renderer)
  renderer = new THREE.WebGLRenderer({ antialias: true });
  renderer.setSize(threeContainer.value.clientWidth, threeContainer.value.clientHeight);
  renderer.setPixelRatio(window.devicePixelRatio); // 优化高DPI屏幕显示
  threeContainer.value.appendChild(renderer.domElement);

  // 4. 光源 (Light) - GLTF 模型通常需要光源
  const ambientLight = new THREE.AmbientLight(0xffffff, 0.8); // 增加环境光强度
  scene.add(ambientLight);
  const directionalLight = new THREE.DirectionalLight(0xffffff, 1); // 增加平行光强度
  directionalLight.position.set(1, 1, 1).normalize(); // 设置光源方向
  scene.add(directionalLight);

  // 5. 动画循环
  animate();

  // 6. 处理窗口大小变化
  window.addEventListener('resize', onWindowResize);
};

const loadModel = (path) => {
  // 如果路径为空，则移除当前模型并停止加载
  if (!path) {
    if (currentModel) {
      scene.remove(currentModel);
      disposeObject(currentModel); // 彻底清理旧模型资源
      currentModel = null;
    }
    originalMaterials.clear(); // 清理原始材质存储
    return;
  }

  // 移除旧模型（如果有的话）
  if (currentModel) {
    scene.remove(currentModel);
    disposeObject(currentModel); // 彻底清理旧模型资源
    currentModel = null;
  }
  originalMaterials.clear(); // 清理旧模型的原始材质存储

  const loader = new GLTFLoader();
  loader.load(
    path,
    (gltf) => {
      currentModel = gltf.scene;

      // 遍历模型并存储原始材质的克隆，以便后续恢复
      currentModel.traverse((node) => {
        if (node.isMesh) {
          if (Array.isArray(node.material)) {
            originalMaterials.set(node.uuid, node.material.map(m => m.clone()));
          } else {
            originalMaterials.set(node.uuid, node.material.clone());
          }
        }
      });
      
      // 自动调整模型大小和位置，使其居中并适合视图
      const box = new THREE.Box3().setFromObject(currentModel);
      const center = box.getCenter(new THREE.Vector3());
      const size = box.getSize(new THREE.Vector3());

      // 修正：将模型中心移到世界坐标原点
      currentModel.position.sub(center);

      // 缩放模型使其适合视图
      const maxDim = Math.max(size.x, size.y, size.z);
      const fov = camera.fov * (Math.PI / 180); // 将 FOV 从度转换为弧度
      let cameraZ = Math.abs(maxDim / 2 / Math.tan(fov / 2));
      cameraZ *= 1.5; // 增加边距系数，使模型在视图中显得更小，留出更多“呼吸空间” (可调)
      camera.position.z = cameraZ;
      camera.lookAt(0, 0, 0); // 确保相机看向模型中心

      scene.add(currentModel);
      console.log('Model loaded:', path);

      // 应用初始的缩放和颜色
      applyModelScale(props.modelScale);
      applyModelColor(props.modelColor); // 首次加载时应用颜色或恢复原始
    },
    (xhr) => {
      console.log((xhr.loaded / xhr.total * 100) + '% loaded');
    },
    (error) => {
      console.error('An error occurred while loading the model:', error);
      // 可以在这里添加一个视觉提示，例如显示错误文本
    }
  );
};

// 应用模型缩放
const applyModelScale = (scale) => {
  if (currentModel) {
    currentModel.scale.set(scale, scale, scale);
  }
};

// 应用模型颜色或恢复原始颜色
const applyModelColor = (colorString) => {
  if (!currentModel) return;

  // 如果 colorString 为 null, undefined 或空字符串，则恢复原始材质
  if (!colorString) {
    currentModel.traverse((node) => {
      if (node.isMesh && originalMaterials.has(node.uuid)) {
        node.material = originalMaterials.get(node.uuid);
        // 确保材质更新
        const materials = Array.isArray(node.material) ? node.material : [node.material];
        materials.forEach(m => {
          if (m && m.isMaterial) m.needsUpdate = true;
        });
      }
    });
    return; // 恢复后直接返回
  }

  // 否则，应用新颜色
  const newColor = new THREE.Color(colorString);
  currentModel.traverse((node) => {
    if (node.isMesh) {
      const materials = Array.isArray(node.material) ? node.material : [node.material];
      materials.forEach(material => {
        // 尝试修改现有材质的颜色属性，以保留其他PBR属性（如粗糙度、金属度等）
        if (material && (material.isMeshStandardMaterial || material.isMeshBasicMaterial || material.isMeshLambertMaterial)) {
          material.color.copy(newColor);
          material.needsUpdate = true;
        } else {
          // 如果材质类型不支持直接修改颜色，或者不是我们预期的材质类型
          // 暂时不处理，或者可以替换为简单的MeshBasicMaterial，但这会丢失所有原始材质属性
          console.warn(`Material type ${material.type} might not support direct color modification or is not handled. Original properties might be lost if overridden.`);
          // 示例：如果需要强制覆盖，可以这样：
          // const newBasicMaterial = new THREE.MeshBasicMaterial({ color: newColor });
          // if (material && material.isMaterial) material.dispose(); // 释放旧材质
          // node.material = newBasicMaterial;
          // node.material.needsUpdate = true;
        }
      });
    }
  });
};


// 辅助函数：彻底清理 Three.js 对象及其几何体和材质
const disposeObject = (object) => {
  object.traverse((node) => {
    if (node.isMesh) {
      if (node.geometry) {
        node.geometry.dispose();
      }
      if (node.material) {
        // 检查材质是否是数组
        if (Array.isArray(node.material)) {
          node.material.forEach(material => {
            if (material.isMaterial) material.dispose();
          });
        } else {
          if (node.material.isMaterial) node.material.dispose();
        }
      }
    }
  });
};

const animate = () => {
  animationFrameId = requestAnimationFrame(animate);

  if (currentModel && props.enableRotation) { // 根据 enableRotation prop 决定是否旋转
    currentModel.rotation.x += props.rotationSpeed; // 使用 props 的旋转速度
    currentModel.rotation.y += props.rotationSpeed;
  }

  renderer.render(scene, camera);
};

const onWindowResize = () => {
  if (camera && renderer && threeContainer.value) {
    camera.aspect = threeContainer.value.clientWidth / threeContainer.value.clientHeight;
    camera.updateProjectionMatrix();
    renderer.setSize(threeContainer.value.clientWidth, threeContainer.value.clientHeight);
  }
};

// 监听 modelPath 变化以加载新模型
watch(() => props.modelPath, (newPath) => {
  loadModel(newPath);
}, { immediate: true }); // immediate: true 确保在组件挂载时如果 modelPath 有值也会立即触发

// 监听 enableRotation 变化
watch(() => props.enableRotation, () => {
  // animate 循环会自行响应 enableRotation 的改变，无需额外处理
});

// 监听 modelScale 变化以应用新的缩放
watch(() => props.modelScale, (newScale) => {
  applyModelScale(newScale);
});

// 监听 modelColor 变化以应用新的颜色或恢复原始颜色
watch(() => props.modelColor, (newColor) => {
  applyModelColor(newColor);
});


// Vue 组件挂载时初始化 Three.js
onMounted(() => {
  if (threeContainer.value) {
    initThree();
  }
});

// Vue 组件卸载时清理 Three.js 资源
onUnmounted(() => {
  cancelAnimationFrame(animationFrameId); // 停止动画循环
  window.removeEventListener('resize', onWindowResize);

  if (renderer) {
    renderer.dispose(); // 释放 WebGL 资源
    renderer.domElement.remove(); // 移除 DOM 元素
  }
  if (scene) {
    disposeObject(scene); // 清理场景中的所有对象 (包括当前模型及其材质)
    scene = null;
  }
  // 额外清理存储的原始材质克隆
  originalMaterials.forEach(material => {
    if (Array.isArray(material)) {
      material.forEach(m => { if (m && m.isMaterial) m.dispose(); });
    } else if (material && material.isMaterial) {
      material.dispose();
    }
  });
  originalMaterials.clear(); // 清空 map

  camera = null;
  renderer = null;
  currentModel = null;
});
</script>

<style scoped>
.three-container {
  width: 100%;
  height: 600px; /* 增加高度以便更好地展示模型 */
  background-color: #eee;
  display: flex;
  justify-content: center;
  align-items: center;
  position: relative; /* 用于占位符消息定位 */
  border-radius: 8px;
  overflow: hidden; /* 确保模型不会溢出容器 */
}

.placeholder-message {
  position: absolute;
  color: #888;
  font-size: 1.2em;
  text-align: center;
  padding: 20px;
}
</style>