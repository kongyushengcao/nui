<!-- src/views/TextTo3DView.vue -->
<template>
  <div class="text-to-3d-container">
    <h2>文本生成3D模型</h2>
    <textarea
      v-model="textDescription"
      placeholder="输入3D模型的描述，例如：一个红色的球体，上面有一个蓝色的立方体"
      rows="5"
      class="text-input"
    ></textarea>
    <button @click="generateModel" :disabled="isLoading" class="generate-button">
      {{ isLoading ? '生成中...' : '生成3D模型' }}
    </button>

    <p v-if="errorMessage" class="error-message">{{ errorMessage }}</p>
    <p v-if="generatedModelPath" class="success-message">模型已生成：<a :href="generatedModelPath" target="_blank">{{ generatedModelPath.split('/').pop() }}</a></p>
  </div>
</template>

<script setup>
import { ref, defineEmits, defineProps, watch } from 'vue';
import { generate3DModelFromText } from '../api/modelService';

const props = defineProps({
  initialDescription: { // 用于从图片分析视图接收文本描述
    type: String,
    default: ''
  }
});

const textDescription = ref(props.initialDescription);
const isLoading = ref(false);
const errorMessage = ref('');
const generatedModelPath = ref('');

const emits = defineEmits(['model-generated']);

// 监听 initialDescription prop 的变化，更新 textarea 内容
watch(() => props.initialDescription, (newVal) => {
  if (newVal) {
    textDescription.value = newVal;
    // 如果需要，可以在这里自动触发模型生成
    // generateModel();
  }
});

const generateModel = async () => {
  if (!textDescription.value.trim()) {
    errorMessage.value = '请输入模型描述。';
    return;
  }

  isLoading.value = true;
  errorMessage.value = '';
  generatedModelPath.value = '';

  try {
    const path = await generate3DModelFromText(textDescription.value);
    generatedModelPath.value = path;
    emits('model-generated', path); // 向上层组件传递生成的模型路径
  } catch (error) {
    console.error('Failed to generate 3D model:', error);
    errorMessage.value = '生成模型失败，请检查后端服务或描述是否正确。';
  } finally {
    isLoading.value = false;
  }
};
</script>

<style scoped>
.text-to-3d-container {
  padding: 20px;
  max-width: 600px;
  margin: 0 auto;
  background-color: #fff;
  border-radius: 8px;
  box-shadow: 0 2px 10px rgba(0, 0, 0, 0.05);
}

h2 {
  color: #333;
  margin-bottom: 20px;
}

.text-input {
  width: 100%;
  padding: 10px;
  margin-bottom: 15px;
  border: 1px solid #ddd;
  border-radius: 4px;
  font-size: 16px;
  box-sizing: border-box; /* Include padding in width */
}

.generate-button {
  background-color: #007bff;
  color: white;
  padding: 10px 20px;
  border: none;
  border-radius: 4px;
  cursor: pointer;
  font-size: 16px;
  transition: background-color 0.3s ease;
}

.generate-button:hover:not(:disabled) {
  background-color: #0056b3;
}

.generate-button:disabled {
  background-color: #cccccc;
  cursor: not-allowed;
}

.error-message {
  color: red;
  margin-top: 10px;
}

.success-message {
  color: green;
  margin-top: 10px;
  word-break: break-all; /* Prevent long paths from overflowing */
}
</style>