<script setup>
import { computed, nextTick, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { PenLine, Plus, RefreshCw, RotateCcw } from 'lucide-vue-next'
import AppPagination from '@/components/AppPagination.vue'
import EmptyState from '@/components/EmptyState.vue'
import StatusTag from '@/components/StatusTag.vue'
import ProductCover from '@/views/products/ProductCover.vue'
import { useAuthStore } from '@/stores/auth'
import { formatCentsToYuan, formatUtcToLocal, yuanToCents } from '@/utils/format'
import {
  listMyProducts,
  offShelfMyProduct,
  onShelfMyProduct,
  updateMyProduct,
} from './myProductsMock'

const router = useRouter()
const authStore = useAuthStore()

const loading = ref(true)
const loadError = ref('')
const allItems = ref([])
const statusFilter = ref('all')
const page = ref(1)
const pageSize = ref(5)

const dialogVisible = ref(false)
const viewVisible = ref(false)
const viewingItem = ref(null)
const saving = ref(false)
const editingId = ref('')
const formRef = ref(null)

const form = reactive({
  title: '',
  category_id: null,
  price: '',
  description: '',
  contact_info: '',
})

const categories = [
  { id: 1, name: '书籍教材' },
  { id: 2, name: '数码电子' },
  { id: 3, name: '生活用品' },
  { id: 4, name: '运动户外' },
  { id: 5, name: '服饰鞋包' },
  { id: 6, name: '其他闲置' },
]

const statusFilters = [
  { value: 'all', label: '全部' },
  { value: 'on_sale', label: '在售' },
  { value: 'off_shelf', label: '已下架' },
  { value: 'taken_down', label: '违规下架' },
]

const isLoggedIn = computed(() => authStore.isLoggedIn)
const isAdmin = computed(() => authStore.userInfo?.role === 'admin')
const currentUserId = computed(() =>
  authStore.userInfo?.id !== undefined && authStore.userInfo?.id !== null
    ? String(authStore.userInfo.id)
    : ''
)
const canManage = computed(
  () => isLoggedIn.value && !isAdmin.value && Boolean(currentUserId.value)
)

function isTakenDown(item) {
  return item?.moderation_status === 'taken_down'
}

function matchesStatus(item) {
  if (statusFilter.value === 'taken_down') return isTakenDown(item)
  if (statusFilter.value === 'on_sale') {
    return item.status === 'on_sale' && !isTakenDown(item)
  }
  if (statusFilter.value === 'off_shelf') {
    return item.status === 'off_shelf' && !isTakenDown(item)
  }
  return true
}

const filteredItems = computed(() => allItems.value.filter(matchesStatus))
const total = computed(() => filteredItems.value.length)
const pagedItems = computed(() => {
  const start = (page.value - 1) * pageSize.value
  return filteredItems.value.slice(start, start + pageSize.value)
})

const statusCounts = computed(() => ({
  all: allItems.value.length,
  on_sale: allItems.value.filter(
    (item) => item.status === 'on_sale' && !isTakenDown(item)
  ).length,
  off_shelf: allItems.value.filter(
    (item) => item.status === 'off_shelf' && !isTakenDown(item)
  ).length,
  taken_down: allItems.value.filter(isTakenDown).length,
}))

function formatDate(value) {
  return formatUtcToLocal(value, { fallback: '--' }).slice(0, 10)
}

async function loadProducts() {
  if (!canManage.value) {
    loading.value = false
    allItems.value = []
    return
  }

  loading.value = true
  loadError.value = ''
  try {
    allItems.value = await listMyProducts({ sellerId: currentUserId.value })
    if (page.value > 1 && pagedItems.value.length === 0 && total.value > 0) {
      page.value = 1
    }
  } catch (error) {
    allItems.value = []
    loadError.value = error?.message || '我的商品加载失败，请稍后重试'
  } finally {
    loading.value = false
  }
}

function selectStatus(value) {
  statusFilter.value = value
  page.value = 1
}

function handlePageChange(payload) {
  page.value = payload.page
  pageSize.value = payload.pageSize
}

function openEdit(item) {
  if (isTakenDown(item)) return
  editingId.value = item.id
  form.title = item.title
  form.category_id = item.category_id
  form.price = formatCentsToYuan(item.price_cents)
  form.description = item.description
  form.contact_info = item.contact_info
  dialogVisible.value = true
  nextTick(() => formRef.value?.clearValidate())
}

function validatePrice(_rule, value, callback) {
  if (value === '' || value === null || value === undefined) {
    callback(new Error('请输入商品价格'))
    return
  }
  const cents = yuanToCents(String(value).trim())
  if (!Number.isFinite(cents) || cents <= 0) {
    callback(new Error('请输入大于 0 的有效金额'))
    return
  }
  if (cents > 10000000) {
    callback(new Error('商品价格不能超过 100000 元'))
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
}

async function saveEdit() {
  if (!formRef.value) return
  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return

  const category = categories.find((item) => item.id === form.category_id)
  saving.value = true
  try {
    await updateMyProduct(editingId.value, {
      title: form.title.trim(),
      category_id: Number(form.category_id),
      category_name: category?.name || '',
      price_cents: yuanToCents(String(form.price).trim()),
      description: form.description.trim(),
      contact_info: form.contact_info.trim(),
    })
    ElMessage.success('已保存（本地演示数据，刷新后恢复）')
    dialogVisible.value = false
    await loadProducts()
  } catch (error) {
    ElMessage.error(error?.message || '保存失败，请稍后重试')
  } finally {
    saving.value = false
  }
}

async function handleOffShelf(item) {
  try {
    await ElMessageBox.confirm(
      '下架后商品将从商品大厅移除，详情页会隐藏联系方式。',
      '确认下架商品？',
      { confirmButtonText: '确认下架', cancelButtonText: '取消', type: 'warning' }
    )
  } catch {
    return
  }

  try {
    await offShelfMyProduct(item.id)
    ElMessage.success('已下架（本地演示数据）')
    await loadProducts()
  } catch (error) {
    ElMessage.error(error?.message || '下架失败，请稍后重试')
  }
}

async function handleOnShelf(item) {
  try {
    await ElMessageBox.confirm('重新上架后商品会再次出现在商品大厅。', '确认重新上架？', {
      confirmButtonText: '确认上架',
      cancelButtonText: '取消',
      type: 'info',
    })
  } catch {
    return
  }

  try {
    await onShelfMyProduct(item.id)
    ElMessage.success('已重新上架（本地演示数据）')
    await loadProducts()
  } catch (error) {
    ElMessage.error(error?.message || '上架失败，请稍后重试')
  }
}

function openView(item) {
  viewingItem.value = item
  viewVisible.value = true
}

function goPublish() {
  router.push('/products/create')
}

function goLogin() {
  router.push('/login')
}

onMounted(() => {
  // 管理员不进入个人商品管理，直接引导到后台商品管理页
  if (isAdmin.value) {
    router.replace('/admin/products')
    return
  }
  loadProducts()
})
</script>

<template>
  <div v-if="!isLoggedIn" class="my-products my-products--gate">
    <EmptyState description="请先登录后查看“我的商品”">
      <el-button type="primary" @click="goLogin">去登录</el-button>
    </EmptyState>
  </div>

  <div v-else-if="isAdmin" class="my-products my-products--gate">
    <EmptyState
      description="管理员账号不进入个人商品管理；请前往后台“商品管理”处理全站商品。"
    >
      <el-button type="primary" @click="router.push('/admin/products')">
        前往后台商品管理
      </el-button>
    </EmptyState>
  </div>

  <div v-else-if="!currentUserId" class="my-products my-products--gate">
    <EmptyState description="当前登录信息不完整，无法识别用户，请重新登录">
      <el-button type="primary" @click="goLogin">重新登录</el-button>
    </EmptyState>
  </div>

  <section v-else class="my-products">
    <div class="my-products__toolbar">
      <div class="my-products__filters" role="tablist" aria-label="我的商品状态筛选">
        <button
          v-for="filter in statusFilters"
          :key="filter.value"
          type="button"
          :class="['filter-chip', { 'is-active': statusFilter === filter.value }]"
          @click="selectStatus(filter.value)"
        >
          {{ filter.label }}
          <span class="filter-chip__count">{{ statusCounts[filter.value] }}</span>
        </button>
      </div>

      <div class="my-products__actions">
        <el-button :icon="RefreshCw" :loading="loading" @click="loadProducts">
          刷新
        </el-button>
        <el-button type="primary" :icon="Plus" @click="goPublish">发布商品</el-button>
      </div>
    </div>

    <p class="my-products__hint">
      当前为本地演示数据：编辑、下架、重新上架只修改当前页面内存，刷新后恢复初始值。
    </p>

    <div v-loading="loading" class="my-products__body">
      <div v-if="loadError && !loading" class="my-products__state">
        <EmptyState scene="archive-empty" :description="loadError">
          <el-button type="primary" :icon="RefreshCw" @click="loadProducts">
            重新加载
          </el-button>
        </EmptyState>
      </div>

      <div v-else-if="pagedItems.length" class="my-product-list">
        <article v-for="item in pagedItems" :key="item.id" class="my-product">
          <ProductCover
            class="my-product__cover"
            :src="item.cover_image_url"
            :alt="item.title"
            :category-name="item.category_name"
            variant="card"
          />

          <div class="my-product__body">
            <div class="my-product__head">
              <h3 class="my-product__title">{{ item.title }}</h3>
              <div class="my-product__tags">
                <StatusTag
                  v-if="isTakenDown(item)"
                  type="moderation"
                  status="taken_down"
                  size="small"
                />
                <StatusTag v-else type="product" :status="item.status" size="small" />
              </div>
            </div>

            <p class="my-product__meta">
              {{ item.category_name }}
              <span aria-hidden="true">·</span>
              发布于 {{ formatDate(item.created_at) }}
            </p>

            <p class="my-product__price">
              <span>¥</span>
              {{ formatCentsToYuan(item.price_cents) }}
            </p>

            <p v-if="isTakenDown(item)" class="my-product__notice">
              违规原因：{{ item.taken_down_reason || '未提供' }}；卖家不可编辑或重新上架。
            </p>

            <div class="my-product__actions">
              <el-button text size="small" @click="openView(item)">查看</el-button>

              <el-button
                v-if="!isTakenDown(item)"
                text
                size="small"
                :icon="PenLine"
                @click="openEdit(item)"
              >
                编辑
              </el-button>

              <el-button
                v-if="item.status === 'on_sale' && !isTakenDown(item)"
                text
                size="small"
                type="warning"
                @click="handleOffShelf(item)"
              >
                下架
              </el-button>

              <el-button
                v-else-if="item.status === 'off_shelf' && !isTakenDown(item)"
                text
                size="small"
                type="primary"
                :icon="RotateCcw"
                @click="handleOnShelf(item)"
              >
                重新上架
              </el-button>
            </div>
          </div>
        </article>
      </div>

      <EmptyState
        v-else-if="!loading"
        scene="books"
        description="当前筛选条件下没有商品"
      >
        <el-button type="primary" round @click="goPublish">发布商品</el-button>
      </EmptyState>
    </div>

    <div v-if="total > 0" class="my-products__footer">
      <AppPagination
        v-model:page="page"
        v-model:page-size="pageSize"
        :total="total"
        :page-sizes="[5, 10, 20]"
        @change="handlePageChange"
      />
    </div>

    <el-dialog
      v-model="dialogVisible"
      title="编辑商品（本地演示）"
      width="560px"
      destroy-on-close
      append-to-body
    >
      <el-form
        ref="formRef"
        :model="form"
        :rules="rules"
        label-position="top"
        require-asterisk-position="right"
      >
        <el-form-item label="商品标题" prop="title">
          <el-input v-model="form.title" maxlength="64" show-word-limit />
        </el-form-item>

        <div class="edit-row">
          <el-form-item label="商品分类" prop="category_id">
            <el-select v-model="form.category_id" placeholder="请选择分类" style="width: 100%">
              <el-option
                v-for="category in categories"
                :key="category.id"
                :label="category.name"
                :value="category.id"
              />
            </el-select>
          </el-form-item>

          <el-form-item label="价格（元）" prop="price">
            <el-input v-model="form.price" maxlength="10">
              <template #prepend>¥</template>
            </el-input>
          </el-form-item>
        </div>

        <el-form-item label="商品描述" prop="description">
          <el-input
            v-model="form.description"
            type="textarea"
            :rows="4"
            maxlength="1000"
            show-word-limit
          />
        </el-form-item>

        <el-form-item label="联系方式" prop="contact_info">
          <el-input v-model="form.contact_info" maxlength="100" show-word-limit />
        </el-form-item>
      </el-form>

      <p class="edit-note">
        本地演示：保存只修改当前页面内存，不会写入后端；刷新页面后恢复初始数据。
      </p>

      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="saveEdit">保存修改</el-button>
      </template>
    </el-dialog>

    <el-dialog
      v-model="viewVisible"
      title="商品详情（本地演示）"
      width="560px"
      destroy-on-close
      append-to-body
    >
      <div v-if="viewingItem" class="view-detail">
        <ProductCover
          :src="viewingItem.cover_image_url"
          :alt="viewingItem.title"
          :category-name="viewingItem.category_name"
          variant="hero"
        />

        <div class="view-detail__head">
          <h3>{{ viewingItem.title }}</h3>
          <StatusTag
            v-if="isTakenDown(viewingItem)"
            type="moderation"
            status="taken_down"
            size="small"
          />
          <StatusTag v-else type="product" :status="viewingItem.status" size="small" />
        </div>

        <p class="view-detail__price">
          <span>¥</span>
          {{ formatCentsToYuan(viewingItem.price_cents) }}
        </p>

        <div class="view-detail__kv">
          <div class="view-detail__row">
            <span>分类</span>
            <strong>{{ viewingItem.category_name }}</strong>
          </div>
          <div class="view-detail__row">
            <span>发布时间</span>
            <strong class="ct-num">{{ formatDate(viewingItem.created_at) }}</strong>
          </div>
          <div class="view-detail__row">
            <span>最近更新</span>
            <strong class="ct-num">{{ formatDate(viewingItem.updated_at) }}</strong>
          </div>
          <div class="view-detail__row">
            <span>联系方式</span>
            <strong class="ct-num">{{ viewingItem.contact_info || '--' }}</strong>
          </div>
        </div>

        <div class="view-detail__desc">
          <span>商品描述</span>
          <p>{{ viewingItem.description || '暂无描述' }}</p>
        </div>

        <p v-if="isTakenDown(viewingItem)" class="view-detail__notice">
          违规原因：{{ viewingItem.taken_down_reason || '未提供' }}
        </p>
        <p v-else-if="viewingItem.status === 'off_shelf'" class="view-detail__notice">
          下架时间：{{ formatDate(viewingItem.off_shelf_at) }}
        </p>
      </div>

      <template #footer>
        <el-button @click="viewVisible = false">关闭</el-button>
      </template>
    </el-dialog>
  </section>
</template>

<style scoped>
.my-products {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.my-products--gate {
  min-height: 260px;
  justify-content: center;
}

.my-products__toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
}

.my-products__filters {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.filter-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 30px;
  padding: 0 12px;
  border: 1px solid var(--ct-border);
  border-radius: var(--ct-radius-round);
  background-color: var(--ct-bg-canvas);
  font-family: inherit;
  font-size: var(--ct-font-size-xs);
  font-weight: 500;
  color: var(--ct-text-secondary);
  cursor: pointer;
  transition: var(--ct-transition);
}

.filter-chip:hover {
  border-color: var(--ct-border-strong);
  background-color: var(--ct-bg-subtle);
  color: var(--ct-text-primary);
}

.filter-chip.is-active {
  border-color: var(--ct-accent);
  background-color: var(--ct-accent);
  color: var(--ct-bg-surface);
}

.filter-chip__count {
  min-width: 18px;
  padding: 0 5px;
  border-radius: var(--ct-radius-round);
  background-color: var(--ct-bg-subtle);
  color: var(--ct-text-tertiary);
  font-family: var(--ct-font-mono);
  font-size: 10px;
  line-height: 16px;
  text-align: center;
}

.filter-chip.is-active .filter-chip__count {
  background-color: rgba(255, 254, 251, 0.18);
  color: var(--ct-bg-surface);
}

.my-products__actions {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.my-products__hint {
  margin: 0;
  color: var(--ct-text-tertiary);
  font-size: var(--ct-font-size-xs);
  line-height: 1.6;
}

.my-products__body {
  min-height: 300px;
}

.my-product-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.my-product {
  display: flex;
  gap: 14px;
  padding: 12px;
  border: 1px solid var(--ct-border);
  border-radius: var(--ct-radius-lg);
  background-color: var(--ct-bg-surface);
  transition: var(--ct-transition);
}

.my-product:hover {
  border-color: var(--ct-border-strong);
  box-shadow: var(--ct-shadow-sm);
}

.my-product__cover {
  width: 150px;
  flex-shrink: 0;
}

.my-product__body {
  display: flex;
  flex: 1;
  min-width: 0;
  flex-direction: column;
  gap: 4px;
}

.my-product__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
}

.my-product__title {
  min-width: 0;
  color: var(--ct-text-primary);
  font-size: var(--ct-font-size-md);
  font-weight: 600;
  line-height: 1.45;
}

.my-product__tags {
  flex-shrink: 0;
}

.my-product__meta {
  color: var(--ct-text-tertiary);
  font-size: var(--ct-font-size-xs);
}

.my-product__price {
  display: flex;
  align-items: baseline;
  gap: 2px;
  color: var(--ct-accent);
  font-family: var(--ct-font-serif);
  font-size: var(--ct-font-size-xl);
  font-weight: 600;
  line-height: 1.2;
}

.my-product__price span {
  font-family: var(--ct-font-sans);
  font-size: var(--ct-font-size-sm);
  font-weight: 500;
}

.my-product__notice {
  padding: 5px 8px;
  border-radius: var(--ct-radius-sm);
  background-color: var(--ct-danger-soft, #f7e9e7);
  color: var(--ct-danger, #8f4a43);
  font-size: var(--ct-font-size-xs);
  line-height: 1.6;
}

.my-product__actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 2px;
  margin-top: auto;
  padding-top: 4px;
}

.my-products__state {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 260px;
}

.my-products__footer {
  padding-top: 2px;
}

.view-detail {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.view-detail__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
}

.view-detail__head h3 {
  color: var(--ct-text-primary);
  font-family: var(--ct-font-serif);
  font-size: var(--ct-font-size-lg);
  font-weight: 600;
  line-height: 1.4;
}

.view-detail__price {
  display: flex;
  align-items: baseline;
  gap: 2px;
  color: var(--ct-accent);
  font-family: var(--ct-font-serif);
  font-size: var(--ct-font-size-2xl);
  font-weight: 600;
  line-height: 1.2;
}

.view-detail__price span {
  font-family: var(--ct-font-sans);
  font-size: var(--ct-font-size-sm);
  font-weight: 500;
}

.view-detail__kv {
  padding: 4px 0;
  border-top: 1px dashed var(--ct-border-dashed);
  border-bottom: 1px dashed var(--ct-border-dashed);
}

.view-detail__row {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  padding: 5px 0;
  font-size: var(--ct-font-size-sm);
}

.view-detail__row > span {
  flex-shrink: 0;
  color: var(--ct-text-tertiary);
}

.view-detail__row > strong {
  color: var(--ct-text-primary);
  font-weight: 500;
  text-align: right;
}

.view-detail__desc > span {
  display: block;
  margin-bottom: 3px;
  color: var(--ct-text-tertiary);
  font-size: var(--ct-font-size-xs);
}

.view-detail__desc p {
  color: var(--ct-text-secondary);
  font-size: var(--ct-font-size-sm);
  line-height: 1.75;
  white-space: pre-wrap;
}

.view-detail__notice {
  padding: 7px 9px;
  border-radius: var(--ct-radius-sm);
  background-color: var(--ct-bg-canvas);
  color: var(--ct-text-secondary);
  font-size: var(--ct-font-size-xs);
  line-height: 1.6;
}

.edit-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  gap: 14px;
}

.edit-note {
  margin: 4px 0 0;
  color: var(--ct-text-tertiary);
  font-size: var(--ct-font-size-xs);
  line-height: 1.6;
}

@media (max-width: 640px) {
  .my-product {
    flex-direction: column;
  }

  .my-product__cover {
    width: 100%;
  }

  .my-product__head {
    flex-direction: column;
    gap: 6px;
  }

  .edit-row {
    grid-template-columns: 1fr;
    gap: 0;
  }
}
</style>
