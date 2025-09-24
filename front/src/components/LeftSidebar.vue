<!-- src/components/LeftSidebar.vue -->
<template>
  <aside class="sidebar">
    <nav>
      <ul>
        <li>
          <a :class="{ active: currentView === 'textTo3D' }" @click.prevent="$emit('navigate', 'textTo3D')">
            文本生成3D模型
          </a>
        </li>
        <li>
          <a :class="{ active: currentView === 'imageAnalysis' }" @click.prevent="$emit('navigate', 'imageAnalysis')">
            图片分析
          </a>
        </li>
        <!-- 您可以在这里添加更多导航项 -->
      </ul>
    </nav>
  </aside>
</template>

<script setup>
import { defineProps, defineEmits } from 'vue';

// 定义 props，用于接收当前激活的视图名称
defineProps({
  currentView: {
    type: String,
    required: true
  },
});

// 定义 emits，用于向父组件发出导航事件
defineEmits(['navigate']);
</script>

<style scoped>
.sidebar {
  width: 200px;
  background-color: #f4f4f4;
  padding: 20px;
  box-shadow: 2px 0 5px rgba(0, 0, 0, 0.1);
  height: 100vh; /* 占据整个视口高度 */
  position: fixed; /* 固定在左侧 */
  left: 0;
  top: 0;
  box-sizing: border-box; /* 确保 padding 不会增加宽度 */
}

.sidebar ul {
  list-style: none;
  padding: 0;
  margin: 0;
}

.sidebar li {
  margin-bottom: 10px;
}

.sidebar a {
  display: block;
  padding: 10px 15px;
  text-decoration: none;
  color: #333;
  border-radius: 5px;
  transition: background-color 0.3s ease;
  cursor: pointer; /* 指示可点击 */
}

.sidebar a:hover {
  background-color: #e0e0e0;
}

.sidebar a.active {
  background-color: #007bff;
  color: white;
  font-weight: bold;
}
</style>