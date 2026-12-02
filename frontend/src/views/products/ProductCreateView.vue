<script setup>
import { computed, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Plus, Trash2, Wand2 } from 'lucide-vue-next'
import { PRODUCT_CATEGORIES, createProduct } from './productApi'
import PageHeader from '@/components/PageHeader.vue'
import { yuanToCents } from '@/utils/format'
import ProductCover from './ProductCover.vue'

const router = useRouter()

const formRef = ref(null)
const submitting = ref(false)

const form = reactive({
  title: '',
  category_id: null,
  price: '',
  description: '',
  contact_info: '',
  images: [''],
})

const selectedCategoryName = computed(
  () => PRODUCT_CATEGORIES.find((category) => category.id === form.category_id)?.name || ''
)

const coverPreview = computed(
  () => form.images.find((image) => String(image || '').trim()) || ''
)

const maxPriceCents = 10000000 // 10 万元

function validatePrice(_rule, value, callback) {
  if (value === '' || value === null || value === undefined) {
    callback(new Error('请输入商品价格'))
    return
  }
  const cents = yuanToCents(String(value).trim())
  if (!Number.isFinite(cents) || cents <= 0) {
    callback(new Error('请输入大于 0 的有效金额，最多两位小数'))
    return
  }
  if (cents > maxPriceCents) {
    callback(new Error('商品价格不能超过 100000 元'))
    return
  }
  callback()
}

function validateImages(_rule, value, callback) {
  const images = Array.isArray(value)
    ? value.map((item) => String(item || '').trim()).filter(Boolean)
    : []

  if (images.length > 6) {
    callback(new Error('最多填写 6 张图片'))
    return
  }

  const invalid = images.find(
    (url) => url.length > 512 || !/^(https?:\/\/|\/)/i.test(url)
  )
  if (invalid) {
    callback(new Error('图片地址需以 http(s):// 或 / 开头，且不超过 512 个字符'))
    return
  }

  callback()
}

const rules = {
  title: [
    { required: true, message: '请输入商品标题', trigger: 'blur' },
    { max: 64, message: '商品标题不超过 64 个字符', trigger: 'blur' },
  ],
  category_id: [{ required: true, message: '请选择商品分类', trigger: 'change' }],
  price: [{ required: true, validator: validatePrice, trigger: 'blur' }],
  description: [
    { required: true, message: '请填写商品描述', trigger: 'blur' },
    { max: 1000, message: '商品描述不超过 1000 个字符', trigger: 'blur' },
  ],
  contact_info: [
    { required: true, message: '请输入联系方式', trigger: 'blur' },
    { max: 100, message: '联系方式不超过 100 个字符', trigger: 'blur' },
  ],
  images: [{ validator: validateImages, trigger: 'blur' }],
}

function addImage() {
  if (form.images.length >= 6) return
  form.images.push('')
}

function removeImage(index) {
  form.images.splice(index, 1)
  if (form.images.length === 0) {
    form.images.push('')
  }
}

/** 一键填入示例内容，方便演示表单校验、封面预览与提交跳转。 */
function fillSample() {
  form.title = '软件工程导论（第六版）九成新'
  form.category_id = 1
  form.price = '25.00'
  form.description =
    '课本干净无涂画，附赠期末复习笔记与课堂重点整理，图书馆一楼面交，时间可协商。'
  form.contact_info = '13800000002'
  form.images = ['/illustrations/campus-desk-books.jpg']
  formRef.value?.clearValidate()
  ElMessage.success('已填入示例内容')
}

async function handleSubmit() {
  if (!formRef.value) return

  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return

  const priceCents = yuanToCents(String(form.price).trim())
  const images = form.images
    .map((image) => String(image || '').trim())
    .filter(Boolean)

  submitting.value = true
  try {
    const created = await createProduct({
      title: form.title.trim(),
      price_cents: priceCents,
      category_id: Number(form.category_id),
      description: form.description.trim(),
      contact_info: form.contact_info.trim(),
      images,
    })

    ElMessage.success('发布成功，正在跳转商品详情')
    if (created?.id) {
      router.replace(`/products/${created.id}`)
    } else {
      router.replace('/products')
    }
  } catch (error) {
    ElMessage.error(error?.message || '发布失败，请稍后重试')
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <div class="ct-page create-page">
    <PageHeader
      :back="{ to: '/products', label: '商品大厅' }"
      title="发布商品"
      description="写清成色、价格与交易方式，方便同学快速做决定。"
    >
      <template #actions>
        <el-button :icon="Wand2" round @click="fillSample">填入示例</el-button>
      </template>
    </PageHeader>

    <section class="ct-panel">
      <div class="ct-panel__header">
        <span class="ct-panel__title">商品信息</span>
        <span class="create-panel__hint">带 * 的为必填项</span>
      </div>

      <div class="ct-panel__body">
        <el-form
          ref="formRef"
          :model="form"
          :rules="rules"
          label-position="top"
          require-asterisk-position="right"
          class="create-form"
          @submit.prevent="handleSubmit"
        >
          <el-form-item label="商品标题" prop="title">
            <el-input
              v-model="form.title"
              placeholder="如：软件工程导论（第六版）九成新"
              maxlength="64"
              show-word-limit
            />
          </el-form-item>

          <div class="create-form__row">
            <el-form-item label="商品分类" prop="category_id" class="create-form__category">
              <el-select
                v-model="form.category_id"
                placeholder="请选择分类"
                style="width: 100%"
              >
                <el-option
                  v-for="category in PRODUCT_CATEGORIES"
                  :key="category.id"
                  :label="category.name"
                  :value="category.id"
                />
              </el-select>
            </el-form-item>

            <el-form-item label="价格（元）" prop="price" class="create-form__price">
              <el-input v-model="form.price" placeholder="如：25.00" maxlength="10">
                <template #prepend>¥</template>
              </el-input>
            </el-form-item>
          </div>

          <el-form-item label="商品描述" prop="description">
            <el-input
              v-model="form.description"
              type="textarea"
              :rows="5"
              placeholder="描述成色、使用情况、配件与交易地点等，最多 1000 字"
              maxlength="1000"
              show-word-limit
            />
          </el-form-item>

          <el-form-item label="联系方式" prop="contact_info">
            <el-input
              v-model="form.contact_info"
              placeholder="手机号或微信号，便于买家联系"
              maxlength="100"
              show-word-limit
            />
          </el-form-item>

          <el-form-item label="商品图片" prop="images">
            <div class="image-editor">
              <div
                v-for="(image, index) in form.images"
                :key="index"
                class="image-editor__row"
              >
                <span class="image-editor__index">{{ index === 0 ? '封面' : index + 1 }}</span>
                <el-input
                  v-model="form.images[index]"
                  placeholder="/illustrations/campus-desk-books.jpg 或 https://..."
                  maxlength="512"
                />
                <el-button
                  text
                  type="danger"
                  :icon="Trash2"
                  aria-label="删除图片"
                  @click="removeImage(index)"
                />
              </div>

              <el-button
                v-if="form.images.length < 6"
                text
                :icon="Plus"
                class="image-editor__add"
                @click="addImage"
              >
                添加图片链接
              </el-button>

              <div v-if="coverPreview" class="image-editor__preview">
                <ProductCover
                  :src="coverPreview"
                  :alt="form.title || '商品封面预览'"
                  :category-name="selectedCategoryName"
                />
                <p>封面预览</p>
              </div>

              <p class="create-form__hint">
                选填，最多 6 张，首张作为封面。支持站内路径（如
                <code>/illustrations/campus-desk-books.jpg</code>）或 http(s) 图片链接；
                图片加载失败时会自动展示分类占位图。
              </p>
            </div>
          </el-form-item>

          <div class="create-form__actions">
            <router-link to="/products">
              <el-button>取消</el-button>
            </router-link>
            <el-button type="primary" native-type="submit" :loading="submitting">
              确认发布
            </el-button>
          </div>
        </el-form>
      </div>
    </section>
  </div>
</template>

<style scoped>
.create-page {
  max-width: 820px;
  margin: 0 auto;
}

.create-panel__hint {
  color: var(--ct-text-tertiary);
  font-size: var(--ct-font-size-xs);
}

.create-form__row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  gap: 16px;
}

.create-form__category,
.create-form__price {
  min-width: 0;
}

.image-editor {
  width: 100%;
}

.image-editor__row {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}

.image-editor__index {
  flex-shrink: 0;
  width: 36px;
  color: var(--ct-text-tertiary);
  font-size: var(--ct-font-size-xs);
  font-weight: 500;
  text-align: right;
}

.image-editor__add {
  margin-top: 2px;
  padding-left: 0;
}

.image-editor__preview {
  width: 180px;
  margin-top: 10px;
}

.image-editor__preview p {
  margin-top: 6px;
  color: var(--ct-text-tertiary);
  font-size: var(--ct-font-size-xs);
  text-align: center;
}

.create-form__hint {
  margin: 8px 0 0;
  color: var(--ct-text-tertiary);
  font-size: var(--ct-font-size-xs);
  line-height: 1.7;
}

.create-form__hint code {
  padding: 1px 4px;
  border-radius: 3px;
  background-color: var(--ct-bg-subtle);
  font-family: var(--ct-font-mono);
  font-size: 11px;
}

.create-form__actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  margin-top: 8px;
}

@media (max-width: 640px) {
  .create-form__row {
    grid-template-columns: 1fr;
    gap: 0;
  }
}
</style>
